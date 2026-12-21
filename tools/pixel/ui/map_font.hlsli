uint4 readGroup(uint i){return prismRows[@TABLE@u+i];}
    float glyphTexel(uint offset){
        uint4 row=prismRows[@INK@u+(offset>>6)];
        return float((row[(offset>>4)&3u]>>((offset&15u)*2))&3u)/3.;
    }
