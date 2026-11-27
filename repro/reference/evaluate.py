import numpy as np
from scipy.spatial.transform import Rotation, Slerp
from scipy.interpolate import interp1d
import matplotlib.pyplot as plt
import typer
import yaml
import json
import os
from string import Template
import re
import sys

app = typer.Typer(pretty_exceptions_enable=False)


def load_poses_tum_format(poses_file: str) -> tuple[np.ndarray, np.ndarray]:
    pose_data = np.genfromtxt(poses_file)
    if pose_data.shape[1] != 8:
        raise Exception(
            f"Pose file {poses_file} does not have the expected format, expected 8 columns, got {pose_data.shape[1]}"
        )
    times = pose_data[:, 0]
    poses = np.zeros((pose_data.shape[0], 4, 4))
    poses[:, :, :] = np.eye(4)
    for i in range(pose_data.shape[0]):
        poses[i, 0:3, 3] = pose_data[i, 1:4]
        poses[i, 0:3, 0:3] = Rotation.from_quat(pose_data[i, 4:8]).as_matrix()
    return times, poses


def get_pose_files(gt_poses_dir: str, localizer_dir: str, config: dict) -> dict:
    """
    Get the ground truth and localization pose files for each sequence defined in the config.
    :param gt_poses_dir: Parent directory of the ground truth poses
    :param localizer_dir: Parent directory of the localization algorithm
    :param config: Configuration dictionary containing sequence definitions
    return: Dictionary with sequence names as keys and ground truth and localization pose files for the split subsequences as values.
    """

    error_msgs = []
    out_files = {}

    for sequence_cnfg in config["sequences"]:
        seq_files = {}
        seq_files["gt"] = os.path.join(gt_poses_dir, sequence_cnfg["name"], "gt_poses.txt")

        loc_seq_dir = os.path.join(localizer_dir, sequence_cnfg["name"])
        if not os.path.exists(loc_seq_dir):
            for i in range(len(sequence_cnfg["start_times"])):
                error_msgs.append(f"{sequence_cnfg['name']}/run_{i + 1}.txt missing in submission!")
            continue

        files = [file for file in os.listdir(loc_seq_dir) if os.path.isfile(os.path.join(loc_seq_dir, file))]

        seq_files["loc"] = []
        for i in range(len(sequence_cnfg["start_times"])):
            filename = f"run_{i + 1}.txt"
            if filename not in files:
                error_msgs.append(f"{sequence_cnfg['name']}/{filename} missing in submission!")
                continue
            seq_files["loc"].append(os.path.join(loc_seq_dir, filename))

        out_files[sequence_cnfg["name"]] = seq_files

    if len(error_msgs) > 0:
        for error_msg in error_msgs:
            print(error_msg, file=sys.stderr)
        raise FileNotFoundError("Missing files in submission!")

    return out_files


def load_data(files: dict, config: dict) -> dict:
    """
    Load the ground truth and localization poses from the files, split the ground truth poses into the defined subsequences

    :param files: Dictionary with sequence names as keys and ground truth and localization pose files for the split subsequences as values.
    :param config: Configuration dictionary containing sequence definitions and start times for subsequences.
    :return: Dictionary with sequence names as keys and ground truth and localization poses for the split subsequences as values.
    """
    data = {sequence_cnfg["name"]: {} for sequence_cnfg in config["sequences"]}

    for sequence_cnfg in config["sequences"]:
        times, poses = load_poses_tum_format(files[sequence_cnfg["name"]]["gt"])
        times_split, poses_split = split_sequence(times, poses, sequence_cnfg)

        data[sequence_cnfg["name"]]["gt"] = [
            {"times": times, "poses": poses} for times, poses in zip(times_split, poses_split)
        ]

        data[sequence_cnfg["name"]]["loc"] = []
        for file in files[sequence_cnfg["name"]]["loc"]:
            times, poses = load_poses_tum_format(file)
            data[sequence_cnfg["name"]]["loc"].append({"times": times, "poses": poses})

    return data


def load_description(localizer_dir: str) -> dict:
    """
    Get the description of the localization algorithm from the decription.json file in the localizer directory.
    :param localizer_dir: Parent directory of the localization algorithm
    :return: Dictionary with the description of the localization algorithm
    """
    description_name = "description.json"
    description_file = os.path.join(localizer_dir, description_name)
    if not os.path.exists(description_file):
        raise FileNotFoundError(f"Missing {description_name} in submission!")

    with open(description_file, "r") as f:
        description = json.load(f)

    if not isinstance(description, dict):
        raise ValueError("Description file does not contain a valid JSON object.")
    expected_keys = ["name", "pdf_url", "code_url", "short_description"]
    error_msgs = []
    for key in expected_keys:
        if key not in description.keys():
            error_msgs.append(f"{description_name} is missing the required field: {key}")
    for key in description.keys():
        if key not in expected_keys:
            error_msgs.append(f"{description_name} has invalid field: {key}")
    if len(error_msgs) > 0:
        for error_msg in error_msgs:
            print(error_msg, file=sys.stderr)
        raise ValueError(f"{description_name} does not follow the expected format!")

    return description


def split_sequence(
    times: np.ndarray, poses: np.ndarray, sequence_cnfg: dict
) -> tuple[list[np.ndarray], list[np.ndarray]]:
    times_split = []
    poses_split = []

    for start_time in sequence_cnfg["start_times"]:
        idxs = np.where(times >= times[0] + start_time)[0]
        times_split.append(times[idxs])
        poses_split.append(poses[idxs])

    return times_split, poses_split


def r2d(radians):
    return 180 / np.pi * radians


def d2r(degrees):
    return np.pi / 180 * degrees


def poses_to_2d(poses: np.ndarray) -> np.ndarray:
    poses_2d = np.zeros((poses.shape[0], 4, 4))
    poses_2d[:, :, :] = np.eye(4)
    poses_2d[:, 0:2, 3] = poses[:, 0:2, 3]
    poses_2d[:, 0:3, 0:3] = Rotation.from_rotvec(
        Rotation.from_matrix(poses[:, 0:3, 0:3]).as_euler("ZYX")[:, 0].reshape(-1, 1) @ np.array([[0.0, 0.0, 1.0]])
    ).as_matrix()

    return poses_2d


def ape(poses1: np.ndarray, poses2: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    dposes = np.linalg.inv(poses1) @ poses2
    transl = np.linalg.norm(dposes[:, 0:3, 3], axis=1)
    rot = np.linalg.norm(Rotation.from_matrix(dposes[:, 0:3, 0:3]).as_rotvec(), axis=1)

    return transl, rot


def ape2d(poses1: np.ndarray, poses2: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return ape(poses_to_2d(poses1), poses_to_2d(poses2))


def interpolate_poses(times_gt: np.ndarray, times_loc: np.ndarray, poses_loc: np.ndarray) -> np.ndarray:
    """
    Interpolate poses_loc to match the time stamps of times_gt. If times_gt is
    not within the range of times_loc, the poses at the first and last time stamps
    of times_loc are extended to match times_gt.

    :param times_gt: Time stamps of the ground truth to interpolate to
    :param times_loc: Time stamps of the localizer poses to interpolate
    :param poses_loc: Localizer poses to interpolate
    :return: Interpolated poses for times_gt
    """
    if times_gt[0] < times_loc[0]:
        times_loc = np.insert(times_loc, 0, times_gt[0], axis=0)
        poses_loc = np.insert(poses_loc, 0, poses_loc[0], axis=0)

    if times_gt[-1] > times_loc[-1]:
        times_loc = np.append(times_loc, times_gt[-1])
        poses_loc = np.append(poses_loc, poses_loc[-1][np.newaxis, :, :], axis=0)

    out_poses = np.zeros((np.shape(times_gt)[0], 4, 4))
    out_poses[:, 3, 3] = 1.0

    interp_transl = interp1d(times_loc, poses_loc[:, 0:3, 3], axis=0)
    out_poses[:, 0:3, 3] = interp_transl(times_gt)
    slerp = Slerp(times_loc, Rotation.from_matrix(poses_loc[:, 0:3, 0:3]))
    out_poses[:, 0:3, 0:3] = slerp(times_gt).as_matrix()

    return out_poses


def calculate_errors(gt_data: dict, loc_data: dict, config: dict) -> dict:
    """
    Calculate the absolute pose errors for the provided ground truth and
    localization data. Also determine the proportion of poses that are within the
    defined pose error thresholds.
    """
    ape_transl, ape_rot = ape2d(gt_data["poses"], loc_data["poses"])
    proportions = np.zeros((len(config["scoring"]["thresholds"])))

    for i, threshold in enumerate(config["scoring"]["thresholds"]):
        proportions[i] = np.sum((ape_transl <= threshold["transl"]) & (ape_rot <= d2r(threshold["rot"]))) / len(
            ape_transl
        )

    return {"transl": ape_transl, "rot": ape_rot, "proportions": proportions}


def check_and_align_time_stamps(
    times_gt: np.ndarray,
    times_loc: np.ndarray,
    poses_loc: np.ndarray,
    sequence_cnfg: dict,
    run_idx: int,
    max_stamp_deviation: float,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Check if ground truth and localization time stamps for:
    - start and end time stamps are within a defined deviation
    - if number of time stamps match and stamps are equal, if not interpolate poses_loc to match times_gt

    :param times_gt: Time stamps of the ground truth poses
    :param times_loc: Time stamps of the localization poses
    :param poses_loc: Localization poses to interpolate
    :param sequence_cnfg: Configuration of the sequence to check
    :return: Aligned time stamps and poses of the localizer
    """
    if times_gt[0] > times_loc[-1] or times_gt[-1] < times_loc[0]:
        raise Exception(
            f"Ground truth time stamps {times_gt[0]} - {times_gt[-1]} do not overlap with localization time stamps {times_loc[0]} - {times_loc[-1]} for sequence {sequence_cnfg['name']}, run {run_idx + 1}!"
        )

    diff_start = np.abs(times_gt[0] - times_loc[0])
    if not diff_start < max_stamp_deviation:
        print(
            f"WARNING: Start time stamp {times_loc[0]} deviates by {diff_start} from ground truth stamp {times_gt[0]} for sequence {sequence_cnfg['name']}, run {run_idx + 1}, is this the correct sequence?",
            file=sys.stderr,
        )

    diff_end = np.abs(times_gt[-1] - times_loc[-1])
    if not diff_end < max_stamp_deviation:
        print(
            f"WARNING: End time stamp {times_loc[-1]} deviates by {diff_end} from ground truth stamp {times_gt[-1]} for sequence {sequence_cnfg['name']}, run {run_idx + 1}, is this the correct sequence?",
            file=sys.stderr,
        )

    if len(times_gt) == len(times_loc) and np.all(np.abs(times_gt - times_loc) < 1e-6):
        return times_loc, poses_loc
    else:
        return times_gt, interpolate_poses(times_gt, times_loc, poses_loc)


def process(data: dict, config: dict) -> dict:
    """
    Calculate error metrics for all sequences.
    """
    results = {name: {} for name in data.keys()}

    sequence_cnfgs = {entry["name"]: entry for entry in config["sequences"]}

    for name, poses in data.items():
        results[name]["times"] = [None] * len(poses["gt"])
        results[name]["ape"] = {}
        results[name]["ape"]["transl"] = [None] * len(poses["gt"])
        results[name]["ape"]["rot"] = [None] * len(poses["gt"])
        results[name]["proportions"] = np.zeros((len(poses["gt"]), len(config["scoring"]["thresholds"])))
        results[name]["size"] = np.zeros((len(poses["gt"]),), dtype=int)

        for run, (run_gt, run_loc) in enumerate(zip(poses["gt"], poses["loc"])):
            run_loc_interp = {}
            run_loc_interp["times"], run_loc_interp["poses"] = check_and_align_time_stamps(
                run_gt["times"],
                run_loc["times"],
                run_loc["poses"],
                sequence_cnfgs[name],
                run,
                config["checks"]["max_stamp_deviation"],
            )
            results[name]["times"][run] = run_gt["times"]
            errors = calculate_errors(run_gt, run_loc_interp, config)

            results[name]["ape"]["transl"][run] = errors["transl"]
            results[name]["ape"]["rot"][run] = errors["rot"]
            results[name]["proportions"][run] = errors["proportions"]
            results[name]["size"][run] = len(run_gt["times"])

    return results


def get_score(proportions: np.ndarray, config: dict) -> float:
    score = 0.0
    prev_proportion = 0.0

    ## this is an average score over all poses, i.e., [0, 100] => 1/N_k * sum_j  (|P_j| - |P_{j-1}|) * \sigma_j

    for proportion, threshold in zip(proportions, config["scoring"]["thresholds"]):
        score += threshold["score"] * float(proportion - prev_proportion)
        prev_proportion = proportion

    return score


def scoring(results: dict, config: dict) -> dict:
    """
    Calculate the scores for all sequences based on the defined pose error thresholds and proportions of poses within these thresholds.
    Iterates over all sequences and runs. Scores are also averaged over runs, sequences, groups (static, dynamic, etc.) and all sequences.
    :param results: Dictionary with sequence names as keys and results for the subsequences as values.
    :param config: Configuration dictionary containing scoring thresholds.
    :return: Scores for all sequences/subsequences.
    """
    group_names = list(set([key.rsplit("_", 1)[0] for key in results.keys()]))
    scores = {}
    scores["groups"] = {group: {"full": {"score": 0.0, "size": 0}, "seqs": {}} for group in group_names}
    scores["full"] = {"score": 0.0, "size": 0}

    for seq, value in results.items():
        group_name = seq.rsplit("_", 1)[0]
        seq_score = {}
        seq_score["full"] = {"score": 0.0, "size": 0}
        seq_score["runs"] = {}
        for run in range(value["proportions"].shape[0]):
            score = get_score(value["proportions"][run], config)
            size = int(value["size"][run])
            seq_score["runs"][f"run_{run+1}"] = {"score": score, "size": size}
            seq_score["full"]["score"] += size * score
            seq_score["full"]["size"] += size
        seq_score["full"]["score"] /= seq_score["full"]["size"]
        scores["groups"][group_name]["seqs"][seq] = seq_score
        scores["groups"][group_name]["full"]["score"] += seq_score["full"]["score"] * seq_score["full"]["size"]
        scores["groups"][group_name]["full"]["size"] += seq_score["full"]["size"]

    for group in scores["groups"].values():
        group["full"]["score"] /= group["full"]["size"]
        scores["full"]["score"] += group["full"]["score"] * group["full"]["size"]
        scores["full"]["size"] += group["full"]["size"]
    scores["full"]["score"] /= scores["full"]["size"]
    return scores


def merge_errors(results: dict, config: dict, seq_filter: str = "") -> dict:
    """
    Merge the errors of all subsequences matching the sequence name prefix defined in the sequence filter into a single dictionary for plotting.
    :param results: Dictionary with sequence names as keys and results for the subsequences as values.
    :param config: Configuration dictionary from which scoring thresholds are taken.
    :param seq_filter: String to filter the subsequences by the name prefix of the sequences. If empty, all subsequences are merged.
    """
    errors = {
        "sample_times": [],
        "proportions": [[] for i in range(len(config["scoring"]["thresholds"]))],
        "size": [],
    }
    errors["ape"] = {"transl": [], "rot": []}
    errors["sample_ape"] = {"transl": [], "rot": []}
    for key, value in results.items():
        if seq_filter and not seq_filter == key.rsplit("_", 1)[0]:
            continue
        for times, transl, rot, proportions, size in zip(
            value["times"],
            value["ape"]["transl"],
            value["ape"]["rot"],
            value["proportions"],
            value["size"],
        ):  # iterate over subsequences
            errors["ape"]["transl"].append(transl)
            errors["ape"]["rot"].append(rot)
            for i, prop in enumerate(proportions):
                errors["proportions"][i].append(prop)
            errors["size"].append(size)
            # generate sample times to discretize the errors over time equally for all subsequences for plots over time
            sample_times = np.arange(0.0, times[-1] - times[0], config["plots"]["time_step"])
            errors["sample_times"].append(sample_times)
            errors["sample_ape"]["transl"].append(np.interp(sample_times + times[0], times, transl))
            errors["sample_ape"]["rot"].append(np.interp(sample_times + times[0], times, rot))
    return errors


def gen_eval_plots(errors_sequences: dict, config: dict, output_dir: str, prefix: str) -> None:
    if not os.path.exists(os.path.join(output_dir, prefix)):
        os.makedirs(os.path.join(output_dir, prefix))
    # -------- error distribution plot --------
    fig = plt.figure()
    ax = fig.gca()
    x = np.arange(1, len(config["scoring"]["thresholds"]) + 2)
    y = []
    labels = []
    for proportions, threshold in zip(errors_sequences["proportions"], config["scoring"]["thresholds"]):
        proportion = np.sum(np.multiply(proportions, errors_sequences["size"])) / np.sum(errors_sequences["size"])
        y.append(proportion)
        labels.append(rf"$\leq({threshold['transl']}\text{{m}}, {threshold['rot']}\degree)$")
    y.append(1.0)
    labels.append(
        rf"$>({config['scoring']['thresholds'][-1]['transl']}\text{{m}}, {config['scoring']['thresholds'][-1]['rot']}\degree)$"
    )
    ax.bar(x, y, tick_label=labels)
    ax.set_xticklabels(ax.get_xticklabels(), rotation=45)
    ax.set_xlabel("error threshold")
    ax.set_ylabel("proportion")
    ax.set_title("Distribution of pose errors")
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, prefix, "error_bins.svg"))

    # -------- score distribution plot --------
    fig = plt.figure()
    ax = fig.gca()
    x = np.arange(1, len(config["scoring"]["thresholds"]) + 2)
    y = []
    labels = []
    prev_proportion = 0.0
    for i, (proportions, threshold) in enumerate(zip(errors_sequences["proportions"], config["scoring"]["thresholds"])):
        proportion = np.sum(np.multiply(proportions, errors_sequences["size"])) / np.sum(errors_sequences["size"])
        y.append(proportion - prev_proportion)
        labels.append(f"${threshold['score']}$")
        prev_proportion = proportion

    y.append(1.0 - prev_proportion)
    labels.append("$0$")
    ax.bar(x, y, tick_label=labels)
    ax.set_xlabel("score")
    ax.set_ylabel("proportion")
    ax.set_title("Distribution of scores")
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, prefix, "score_bins.svg"))

    # -------- convergence plot --------
    time_samples = []
    converged = []

    def is_converged(tr, r):
        return tr < config["plots"]["plot_convergence"]["transl_bound"] and r < r2d(
            config["plots"]["plot_convergence"]["rot_bound"]
        )

    for times, transls, rots in zip(
        errors_sequences["sample_times"],
        errors_sequences["sample_ape"]["transl"],
        errors_sequences["sample_ape"]["rot"],
    ):
        # find the first time stamp where the sequence converged
        convergence_start = np.inf
        last_converged = False
        for i, (time, transl, rot) in enumerate(zip(times, transls, rots)):
            if not is_converged(transl, rot):
                last_converged = False
                continue
            if not last_converged:
                last_converged = True
                convergence_start = time
                continue
            if last_converged and time - convergence_start > config["plots"]["plot_convergence"]["min_duration"]:
                break
        # accumulate convergence over time
        for i, (time, transl, rot) in enumerate(zip(times, transls, rots)):
            if time > config["plots"]["plot_convergence"]["time_max"]:
                continue
            if (
                len(time_samples) == 0 or time_samples[-1] + config["plots"]["time_step"] / 2 < time
            ):  # add new time sample
                time_samples.append(time)
                converged.append([float(time >= convergence_start)])
            else:  # add to existing time sample
                converged[i].append(float(time >= convergence_start))
    means = np.zeros((len(time_samples),))
    for i, conv in enumerate(converged):
        means[i] = np.mean(conv)

    fig = plt.figure()
    ax = fig.gca()
    ax.plot(time_samples, means)
    ax.grid()
    ax.set_xlabel("time [s]")
    ax.set_ylabel("proportion converged")
    ax.set_title("Sequence convergence over time")
    ax.set_ylim([-0.05, 1.05])
    fig.savefig(os.path.join(output_dir, prefix, "convergence.svg"))

    # -------- errors over time plot --------
    # assign all errors to corresponding time stamps, clamp translation error for better visualization
    time_samples = []
    err_transl = []
    err_rot = []
    for times, transls, rots in zip(
        errors_sequences["sample_times"],
        errors_sequences["sample_ape"]["transl"],
        errors_sequences["sample_ape"]["rot"],
    ):
        for i, (time, transl, rot) in enumerate(zip(times, transls, rots)):
            if time > config["plots"]["plot_errors"]["time_max"]:
                continue
            if (
                len(time_samples) == 0 or time_samples[-1] + config["plots"]["time_step"] / 2 < time
            ):  # add new time sample
                time_samples.append(time)
                err_transl.append([min(transl, config["plots"]["plot_errors"]["max_transl"])])
                err_rot.append([rot])
            else:  # append to existing time sample
                err_transl[i].append(min(transl, config["plots"]["plot_errors"]["max_transl"]))
                err_rot[i].append(rot)
    # calculate mean and std for each time sample
    mean_std = {
        "mean": {key: np.zeros((len(time_samples),)) for key in ["transl", "rot"]},
        "std": {key: np.zeros((len(time_samples),)) for key in ["transl", "rot"]},
    }
    for i, (transls, rots) in enumerate(zip(err_transl, err_rot)):
        mean_std["mean"]["transl"][i] = np.mean(transls)
        mean_std["mean"]["rot"][i] = np.mean(rots)
        mean_std["std"]["transl"][i] = np.std(transls)
        mean_std["std"]["rot"][i] = np.std(rots)
    fig, ax = plt.subplots(1, 2, sharex=True)
    ax[0].plot(time_samples, mean_std["mean"]["transl"])
    ax[0].fill_between(
        time_samples,
        mean_std["mean"]["transl"] - mean_std["std"]["transl"],
        mean_std["mean"]["transl"] + mean_std["std"]["transl"],
        alpha=0.3,
    )
    ax[0].axhline(config["plots"]["plot_errors"]["max_transl"], c="k", linestyle="--")
    ax[1].plot(time_samples, r2d(mean_std["mean"]["rot"]))
    ax[1].fill_between(
        time_samples,
        r2d(mean_std["mean"]["rot"]) - r2d(mean_std["std"]["rot"]),
        r2d(mean_std["mean"]["rot"]) + r2d(mean_std["std"]["rot"]),
        alpha=0.3,
    )
    ax[0].set_xlabel("time [s]")
    ax[1].set_xlabel("time [s]")
    ax[0].set_ylabel("error [m]")
    ax[1].set_ylabel("error [$\degree$]")
    ax[0].set_title("translation")
    ax[1].set_title("orientation")
    ax[0].grid()
    ax[1].grid()
    fig.suptitle("Errors over time")
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, prefix, "errors_over_time.svg"))


def plot(results: dict, config: dict, output_dir: str, show_plots: bool) -> None:
    seq_filters = ["", "static", "dynamics", "lt_changes", "lt_changes_dynamics"]
    for seq_filter in seq_filters:
        errors_sequences = merge_errors(results, config, seq_filter)
        gen_eval_plots(errors_sequences, config, output_dir, prefix=seq_filter)
        if show_plots:
            print(f"Plots for {'all' if not seq_filter else seq_filter} sequences")
            plt.show()
        plt.close("all")


def write_to_json(score: float, output_dir: str) -> None:
    with open(os.path.join(output_dir, "scores.json"), "w") as f:
        json.dump({"score": score}, f, indent=2)


def generate_detailed_results(scores: dict, description: dict, output_dir: str) -> None:
    """generate the detailed_results.html by reading and pasting properly formatted svgs into the template.html."""

    substitutions = {}

    # add svgs
    plots_svg = []
    for path, _, files in os.walk(output_dir):
        for file in files:
            if file.endswith(".svg"):
                plots_svg.append(os.path.join(path, file))
    for plot_svg in plots_svg:
        key = os.path.relpath(plot_svg, output_dir).split(".")[0].replace("/", "_")
        content = ""
        with open(plot_svg) as f:
            content = f.read()

        content = re.sub(r"<\?xml[\w\W]*?>", "", content)  # remove "<?xml ... ?>" in header
        content = re.sub(r"<\!DOCTYPE [\w\W]*?>", "", content)  # remove "<!DOCTYPE ...>"
        content = re.sub(
            r"(<svg [\w\W]*?) width=\"[\d.pt]*\" height=\"[\d.pt]*\" ([\w\W]*?>)",
            r"\1 \2",
            content,
        )  # remove width and height from svg

        substitutions[key] = content

    # add detailed scores
    for group, group_scores in scores["groups"].items():
        subs_str = ""
        for seq, seq_scores in group_scores["seqs"].items():
            for i, (run, run_score) in enumerate(seq_scores["runs"].items()):
                if i == 0:
                    subs_str += f"<tr> \n \
                   \t <td rowspan='{len(seq_scores['runs'])+1}'>{seq}</td> \n "
                else:
                    subs_str += f"<tr> \n"
                subs_str += f"\t<td>{run}</td> \
                \t<td>{run_score['score']:.2f}</td> \
                </tr>"
            subs_str += f"<tr class='lined'> \n \
                \t<td>overall</td> \
                \t<td>{seq_scores['full']['score']:.2f}</td> \
                </tr>"
        subs_str += f"<tr class='lined'> \n \
                \t<td>overall</td> \
                \t<td></td> \
                \t<td>{group_scores['full']['score']:.2f}</td> \
                </tr>"

        substitutions[group + "_scores"] = subs_str

    # add algorithm description
    for key, value in description.items():
        if key.endswith("_url") and value:
            substitutions[key] = f'<a href="{value}">link</a>'
            continue
        substitutions[key] = value

    detailed_html = ""
    with open(os.path.join(os.path.dirname(os.path.realpath(__file__)), "template.html"), "r") as f:
        src = Template(f.read())
        detailed_html = src.substitute(substitutions)

    with open(os.path.join(output_dir, "detailed_results.html"), "w") as out:
        out.write(detailed_html)


@app.command()
def main(
    config_file: str = typer.Option(help="Config file"),
    gt_poses_dir: str = typer.Option(help="Parent directory of gt_poses files"),
    localizer_dir: str = typer.Option(help="Parent directory of the localization algorithm"),
    output_dir: str = typer.Option(help="Parent directory for the output JSON file and images"),
    show_plots: bool = typer.Option(default=False, help="Flag for deciding if plots are shown"),
):
    with open(config_file) as stream:
        try:
            config = yaml.safe_load(stream)
        except yaml.YAMLError as exc:
            print(exc)
            return

    files = get_pose_files(gt_poses_dir, localizer_dir, config)
    description = load_description(localizer_dir)
    data = load_data(files, config)
    results = process(data, config)

    scores = scoring(results, config)

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    write_to_json(scores["full"]["score"], output_dir)
    plot(results, config, output_dir, show_plots)
    generate_detailed_results(scores, description, output_dir)


if __name__ == "__main__":
    app()
