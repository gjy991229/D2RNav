// Preserve slot identity, including sparse masks and repeated destination IDs.
struct Guide {
    uint area, valid, approx;
    int2 hero;
    float2 fine;
};

float2 targetOffset(Guide g, uint slot) {
    float2 v = float2(pairOf(packet[WF_POINTS + slot-216]) - g.hero) - g.fine;
    // Aim at the HD tower opening. Keep the original logical warp point.
    if (g.area == 6 && ((packet[WF_IDS+(slot>>2)-216] >> (8*(slot&3))) & 255) == 20)
        v += float2(.75, -4.);
    return v;
}
