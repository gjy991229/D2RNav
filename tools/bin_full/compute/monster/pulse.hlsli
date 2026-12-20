uint decoded(uint i){
 if(i>=160u){
 uint code=i-160u;
 return code<64u?(24576u|code):(40960u|((code-64u)<<6));
 }
 if(i==24u)return 4096u;
 if(i>=20u)return 65536u<<(i-20u);
 if(i<12u)return 1u<<i;
 if(i<18u)return 3u<<((i-12u)*2u);
 return i==19u?2560u:8192u;
}
