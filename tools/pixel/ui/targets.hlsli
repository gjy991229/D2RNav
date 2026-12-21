// WayfinderSeedT3 label IDs. Both renderers choose their own palette.
bool isGoal(uint id) {
    return id == 20 || id == 25 || id == 37 || id == 100 || id == 102 ||
           id == 108 || id == 131 || id == 132 || id >= 140;
}

bool isArrived(float2 delta, bool approximate) {
    return !approximate && dot(delta, delta) <= 16;
}
