# Probability map v1

Built only from repaired lt_changes_0 evidence. cells.npz contains the movable-class Beta posterior mean, 95% credible interval, effective support, weighted occupancy probability and thresholded occupancy. protocol.json defines the complete frozen model.

The semantic probability is a model-based score, not a calibrated forecast that an object will physically move. Unobserved semantics remain p=0.5 with a wide interval; fixed/movable label errors and correlated masks remain possible. Mapping uses the expected static contribution (1-p_movable) to each occupied-cell vote. The existing matcher uses the resulting thresholded map; it is not a continuous semantic-weighted matcher. Weak occupied cells and tiny islands become unknown, never invented free space. Existing V1/V2 data remain unchanged.

Coordinates: 5 cm cells, origin [-25,-25,0], row increases with world y; cell_id=row*1000+column. PNG is vertically flipped for y-up display. Raw query drives and reference maps are never used in construction.
