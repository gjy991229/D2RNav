float readFont(uint n){return atlas.Load(int3(n%1024,n/1024,0)).a;}
uint readStart(uint i){
 uint k=4*i;
 return uint(round(readFont(k)*255))|(uint(round(readFont(k+1)*255))<<8)
       |(uint(round(readFont(k+2)*255))<<16)|(uint(round(readFont(k+3)*255))<<24);
}
uint4 readGroup(uint i){return uint4(readStart(i*4),readStart(i*4+1),readStart(i*4+2),readStart(i*4+3));}
float glyphTexel(uint offset){
#ifdef HD_FONT_OFFSET
    float sampleValue=readFont(hdCaption?HD_FONT_OFFSET+(offset>>2):offset+FONT_OFFSET);
    uint packed=uint(round(sampleValue*255.));
    return hdCaption?float((packed>>((offset&3u)*2u))&3u)/3.:sampleValue;
#else
    return readFont(offset+FONT_OFFSET);
#endif
}
