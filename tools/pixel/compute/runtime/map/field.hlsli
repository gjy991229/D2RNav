uint subGroups(uint i){return fetch(0u+i);}
uint subChecks(uint i){return ((fetch(156u+i/2u)>>(15u*(i%2u)))&32767u);}
uint subTiles(uint i){return fetch(279u+((fetch(586u+i/3u)>>(9u*(i%3u)))&511u));}
uint subFirst(uint i){return ((fetch(937u+i/5u)>>(6u*(i%5u)))&63u);}
uint subCount(uint i){return ((fetch(938u+i/6u)>>(5u*(i%6u)))&31u);}
uint freeRect(uint i){return ((fetch(939u+i/2u)>>(15u*(i%2u)))&32767u);}
uint presetInfo(uint i){return fetch(965u+((fetch(984u+i/6u)>>(5u*(i%6u)))&31u));}
uint riverPair(uint i){return fetch(1012u+i);}
uint bInfo(uint i){return fetch(1028u+i);}
uint bOrder(uint i){return fetch(1090u+((fetch(1130u+i/5u)>>(6u*(i%5u)))&63u));}
uint bRow(uint i){return ((fetch(1232u+i/4u)>>(7u*(i%4u)))&127u);}
uint bCell(uint i){return fetch(1418u+((fetch(1451u+i/5u)>>(6u*(i%5u)))&63u));}
uint directionsX(uint i){return fetch(1679u+((fetch(1682u+i/16u)>>(2u*(i%16u)))&3u));}
uint directionsY(uint i){return fetch(1683u+((fetch(1686u+i/16u)>>(2u*(i%16u)))&3u));}
uint turnStep(uint i){return ((fetch(1687u+i/16u)>>(2u*(i%16u)))&3u);}
uint idealDir(uint i){return ((fetch(1689u+i/10u)>>(3u*(i%10u)))&7u);}
uint aroundX(uint i){return fetch(1692u+((fetch(1695u+i/16u)>>(2u*(i%16u)))&3u));}
uint aroundY(uint i){return fetch(1696u+((fetch(1699u+i/16u)>>(2u*(i%16u)))&3u));}
void initFields(){
lookup[0]=uint4(0x90555u,0x0u,0x0u,0x90555u);
lookup[1]=uint4(0x9u,0x7du,0x90755u,0x12u);
lookup[2]=uint4(0xfau,0x90555u,0x1bu,0x1a9u);
lookup[3]=uint4(0x90555u,0x24u,0x226u,0x70344u);
lookup[4]=uint4(0x2du,0x2a3u,0x70344u,0x34u);
lookup[5]=uint4(0x2d3u,0x70344u,0x3bu,0x303u);
lookup[6]=uint4(0x70344u,0x42u,0x333u,0x70344u);
lookup[7]=uint4(0x49u,0x363u,0x50133u,0x50u);
lookup[8]=uint4(0x393u,0x50133u,0x55u,0x39cu);
lookup[9]=uint4(0x50133u,0x5au,0x3a5u,0x50133u);
lookup[10]=uint4(0x5fu,0x3aeu,0x50133u,0x64u);
lookup[11]=uint4(0x3b7u,0xa66u,0x69u,0x3c0u);
lookup[12]=uint4(0xc66u,0x69u,0x528u,0x565u);
lookup[13]=uint4(0x69u,0x6d8u,0x665u,0x69u);
lookup[14]=uint4(0x76eu,0x556u,0x69u,0x822u);
lookup[15]=uint4(0x656u,0x69u,0x8b8u,0x154u);
lookup[16]=uint4(0x69u,0x96cu,0x145u,0x69u);
lookup[17]=uint4(0x980u,0x144u,0x69u,0x994u);
lookup[18]=uint4(0x70244u,0x69u,0x9a4u,0x70244u);
lookup[19]=uint4(0x70u,0x9c4u,0x70244u,0x77u);
lookup[20]=uint4(0x9e4u,0x70244u,0x7eu,0xa04u);
lookup[21]=uint4(0x50133u,0x85u,0xa24u,0x50133u);
lookup[22]=uint4(0x8au,0xa2du,0x50133u,0x8fu);
lookup[23]=uint4(0xa36u,0x50133u,0x94u,0xa3fu);
lookup[24]=uint4(0x50a55u,0x99u,0xa48u,0x50a55u);
lookup[25]=uint4(0x9eu,0xb42u,0x50a55u,0xa3u);
lookup[26]=uint4(0xc3cu,0x50a55u,0xa8u,0xd36u);
lookup[27]=uint4(0x50545u,0xadu,0xe30u,0x50554u);
lookup[28]=uint4(0xb2u,0xe94u,0x50545u,0xb7u);
lookup[29]=uint4(0xef8u,0x50554u,0xbcu,0xf5cu);
lookup[30]=uint4(0x40144u,0xc1u,0xfc0u,0x40144u);
lookup[31]=uint4(0xc5u,0xfd0u,0x40144u,0xc9u);
lookup[32]=uint4(0xfe0u,0x40144u,0xcdu,0xff0u);
lookup[33]=uint4(0x50135u,0xd1u,0x1000u,0x50153u);
lookup[34]=uint4(0xd6u,0x100fu,0x50135u,0xdbu);
lookup[35]=uint4(0x101eu,0x50153u,0xe0u,0x102du);
lookup[36]=uint4(0x40134u,0xe5u,0x103cu,0x40143u);
lookup[37]=uint4(0xe9u,0x1048u,0x40134u,0xedu);
lookup[38]=uint4(0x1054u,0x40143u,0xf1u,0x1060u);
lookup[39]=uint4(0x898013u,0x1898213u,0xa048418u,0x1a04a409u);
lookup[40]=uint4(0xb4444u,0x1040108u,0x8090308u,0x18092012u);
lookup[41]=uint4(0x2224012u,0x898015u,0x1898213u,0x8090413u);
lookup[42]=uint4(0x18092012u,0xbc012u,0x1098113u,0x2098313u);
lookup[43]=uint4(0x10039007u,0x20223007u,0x8090012u,0x18092012u);
lookup[44]=uint4(0x20834014u,0x21834206u,0x9c444u,0x1098113u);
lookup[45]=uint4(0x9848318u,0x19a22309u,0x840016u,0x8090208u);
lookup[46]=uint4(0x18092012u,0xa8344u,0x1098113u,0x8090313u);
lookup[47]=uint4(0x18092012u,0x898017u,0x1898213u,0x10039007u);
lookup[48]=uint4(0x93044u,0x10091012u,0x18833014u,0x19a23206u);
lookup[49]=uint4(0x898013u,0x9048218u,0xb2209u,0x1040108u);
lookup[50]=uint4(0x10091012u,0x898015u,0x8090213u,0xba012u);
lookup[51]=uint4(0x1098113u,0x10039007u,0x80a0012u,0x10832014u);
lookup[52]=uint4(0x803a206u,0x18052007u,0x19033106u,0x19a20044u);
lookup[53]=uint4(0x11849309u,0x19033106u,0x1a2330du,0x843044u);
lookup[54]=uint4(0x1860208u,0x11849309u,0x19a20044u,0x84000bu);
lookup[55]=uint4(0x8038208u,0x1a22007u,0x3b044u,0x10051007u);
lookup[56]=uint4(0x11032106u,0x9048209u,0x10832006u,0x4220du);
lookup[57]=uint4(0x1060108u,0x11049209u,0x84000bu,0x8038208u);
lookup[58]=uint4(0x20832007u,0x21834206u,0x22224044u,0x12049409u);
lookup[59]=uint4(0x2223409u,0x844444u,0x1840208u,0x2220044u);
lookup[60]=uint4(0x10039007u,0x223007u,0x18834044u,0x19833206u);
lookup[61]=uint4(0x1a223044u,0x11849309u,0x1a23309u,0x844344u);
lookup[62]=uint4(0x1840208u,0x2220044u,0x10039007u,0x223007u);
lookup[63]=uint4(0x18834044u,0x18223206u,0x984b344u,0x1a22309u);
lookup[64]=uint4(0x843344u,0x220208u,0x8038344u,0x222007u);
lookup[65]=uint4(0x10833044u,0x11832206u,0x12222044u,0x11049209u);
lookup[66]=uint4(0x1223209u,0x844244u,0x1840208u,0x2220044u);
lookup[67]=uint4(0x10039007u,0x223007u,0x10834044u,0x10222206u);
lookup[68]=uint4(0x904a344u,0x1222209u,0x843244u,0x220208u);
lookup[69]=uint4(0x8038344u,0x222007u,0x3044u,0x181313u);
lookup[70]=uint4(0x10010100u,0x1010c08u,0x1090101u,0x9010101u);
lookup[71]=uint4(0x1010101u,0x18131344u,0x1010000u,0x1000c10u);
lookup[72]=uint4(0xc100101u,0x1010109u,0x13134401u,0x1001813u);
lookup[73]=uint4(0x90101u,0x10010101u,0x101010cu,0x1010901u);
lookup[74]=uint4(0x13440101u,0x18u,0x8081001u,0x44010101u);
lookup[75]=uint4(0x1813u,0x8100100u,0x101000cu,0x10c1001u);
lookup[76]=uint4(0x8160044u,0x12004408u,0x15010101u,0x1010119u);
lookup[77]=uint4(0x1010112u,0x1011201u,0x101u,0x440816u);
lookup[78]=uint4(0x1011915u,0x1120101u,0x10101u,0x44081600u);
lookup[79]=uint4(0x1191315u,0x12010101u,0x8081600u,0x1120044u);
lookup[80]=uint4(0x12000101u,0x16000001u,0x15004408u,0x10119u);
lookup[81]=uint4(0x15000101u,0x131313u,0x13131500u,0x1191500u);
lookup[82]=uint4(0x1191501u,0x13150000u,0x19131513u,0x13150001u);
lookup[83]=uint4(0x12001313u,0x131315u,0x1011200u,0x19131500u);
lookup[84]=uint4(0x15000000u,0x13131513u,0x1120119u,0x17010101u);
lookup[85]=uint4(0x1010107u,0x1014401u,0x1011917u,0x1010701u);
lookup[86]=uint4(0x1440101u,0x1191317u,0x1070101u,0x13150013u);
lookup[87]=uint4(0x19170119u,0x7010101u,0x1010144u,0x1u);
lookup[88]=uint4(0x13171315u,0x7011913u,0xe061401u,0x1244060au);
lookup[89]=uint4(0x10e1401u,0xa000101u,0x1010eu,0x44060a00u);
lookup[90]=uint4(0xe140101u,0x6060a00u,0x1011244u,0x10e0a00u);
lookup[91]=uint4(0xa000001u,0x1124406u,0x14010101u,0x101010eu);
lookup[92]=uint4(0x1010700u,0x1070001u,0x13440606u,0x1000018u);
lookup[93]=uint4(0x10c0810u,0x1000901u,0x440101u,0x15010112u);
lookup[94]=uint4(0x12010119u,0x441600u,0x15011915u,0x15441600u);
lookup[95]=uint4(0x12011913u,0x131500u,0x15131500u,0x17010112u);
lookup[96]=uint4(0x44010119u,0x17011915u,0x17131500u,0x10e06u);
lookup[97]=uint4(0x12440a00u,0x10e0au,0x10107u,0x1344060au);
lookup[98]=uint4(0x10010018u,0x901010cu,0x15081600u,0x12011915u);
lookup[99]=uint4(0x1191713u,0x12010107u,0x60a0001u,0x11010101u);
lookup[100]=uint4(0x1070901u,0x10e060au,0x101010fu,0x10e0606u);
lookup[101]=uint4(0x80b0901u,0x901010fu,0x10f1001u,0xc081001u);
lookup[102]=uint4(0x10e1101u,0x11010107u,0x1070d06u,0x1010e11u);
lookup[103]=uint4(0xf100101u,0x10e110eu,0x100f1001u,0x110f1001u);
lookup[104]=uint4(0x1101010eu,0x10f100eu,0x100e1101u,0x1001010fu);
lookup[105]=uint4(0x10e110fu,0xa0d1101u,0x1001010eu,0x10f0b0cu);
lookup[106]=uint4(0x1101010fu,0x10070901u,0x10e1107u,0x107090eu);
lookup[107]=uint4(0x90f1001u,0x9070901u,0x9010107u,0x1070d0au);
lookup[108]=uint4(0xc0b0901u,0x1070907u,0x901010eu,0x1070c0bu);
lookup[109]=uint4(0x1010e06u,0xa0c1001u,0x10f0b0du,0xf081001u);
lookup[110]=uint4(0xd0a0901u,0x10010107u,0x10e0611u,0xb0d1101u);
lookup[111]=uint4(0x10e0a0cu,0x8100101u,0x6110101u,0x1010f08u);
lookup[112]=uint4(0xa090101u,0x101070cu,0xe110101u,0x70d1101u);
lookup[113]=uint4(0xb090101u,0x1010e0au,0x1070c10u,0x70c1001u);
lookup[114]=uint4(0xd110101u,0x1010f0bu,0x10e0a09u,0x1010f10u);
lookup[115]=uint4(0x10f0b09u,0x110e1101u,0xd061101u,0x10f0808u);
lookup[116]=uint4(0x6061101u,0x10f080bu,0x10f0810u,0x440a0000u);
lookup[117]=uint4(0xd0644u,0xd44u,0xc44u,0xc0844u);
lookup[118]=uint4(0x44080b00u,0x440b0000u,0xa010107u,0xa00010eu);
lookup[119]=uint4(0x9010106u,0x60d1101u,0xc08000du,0xc100100u);
lookup[120]=uint4(0xf0b080bu,0x1010709u,0x1070d11u,0xa000d44u);
lookup[121]=uint4(0xe0a0901u,0xd4401u,0x101440au,0xd440107u);
lookup[122]=uint4(0x1440a00u,0x44010700u,0x440a000du,0xd44010fu);
lookup[123]=uint4(0x144060au,0x4401070cu,0x440a0d06u,0xa0d0644u);
lookup[124]=uint4(0xa0d4401u,0x1014406u,0x810010du,0x11010144u);
lookup[125]=uint4(0x11010d06u,0x100000du,0xc080810u,0x11014401u);
lookup[126]=uint4(0x10d0606u,0xc10u,0xd110e11u,0xb09010du);
lookup[127]=uint4(0x1001000cu,0x10c100fu,0x10c0b0du,0x90f0810u);
lookup[128]=uint4(0x1090e06u,0xd0a0c10u,0x9010e11u,0x60a0901u);
lookup[129]=uint4(0x10010c08u,0x109010fu,0xb000c44u,0xb090144u);
lookup[130]=uint4(0xc4401u,0x1001440bu,0xc440101u,0x1440b00u);
lookup[131]=uint4(0x1070009u,0xf0b0901u,0x440b000cu,0x7000901u);
lookup[132]=uint4(0x8440101u,0x1440b0cu,0x44080b0cu,0x80b0c44u);
lookup[133]=uint4(0x7090144u,0xc084401u,0x101440bu,0xa010101u);
lookup[134]=uint4(0xf080b00u,0x10f0b01u,0x80b010eu,0x44010f08u);
lookup[135]=uint4(0x6060a01u,0x10eu,0xb010f0bu,0x60a0101u);
lookup[136]=uint4(0xf08080bu,0x70c0b00u,0x100f0b01u,0x144010fu);
lookup[137]=uint4(0xe110e0au,0xd0a0001u,0x80b0107u,0xe060a01u);
lookup[138]=uint4(0xc0b0101u,0x7010e0au,0x11070101u,0xa010e06u);
lookup[139]=uint4(0x70c080bu,0x10010701u,0xe110107u,0xd060a01u);
lookup[140]=uint4(0x4401070du,0x44010e0au,0x44010f0bu,0x44060a0du);
lookup[141]=uint4(0x901u,0xd1101u,0xc1001u,0x90e1101u);
lookup[142]=uint4(0x90144u,0xc100144u,0xb0c0844u,0xd110144u);
lookup[143]=uint4(0xa090144u,0x1070000u,0x10f0b00u,0x10f1007u);
lookup[144]=uint4(0x440a0d44u,0x440b0c44u,0xd44010eu,0x9010du);
lookup[145]=uint4(0xc444401u,0xf0b0107u,0x10010d11u,0x4401010cu);
lookup[146]=uint4(0xa010144u,0xf0b010eu,0x80200u,0x140803u);
lookup[147]=uint4(0x200e06u,0x280a09u,0x34180bu,0x401e0eu);
lookup[148]=uint4(0x4c2411u,0xc200fu,0x582a14u,0x103017u);
lookup[149]=uint4(0x683205u,0x74381bu,0x803e1eu,0x784221u);
lookup[150]=uint4(0x904622u,0x883c25u,0x9c0a26u,0x6c5228u);
lookup[151]=uint4(0xa83a1cu,0x74582bu,0xb43c21u,0x843a2eu);
lookup[152]=uint4(0x8c441eu,0xc4602fu,0x144c22u,0x886632u);
lookup[153]=uint4(0x740a26u,0x8c6a34u,0x78421du,0x846c1fu);
lookup[154]=uint4(0x886237u,0xe06423u,0x984431u,0xe87205u);
lookup[155]=uint4(0x144c3bu,0xd4681du,0xf4383cu,0xd83e3eu);
lookup[156]=uint4(0x1007e21u,0xbc4641u,0x10c8042u,0xe40a14u);
lookup[157]=uint4(0x1188a44u,0x1208e05u,0x149449u,0x887c3du);
lookup[158]=uint4(0x740a26u,0x1303e4bu,0x1343a05u,0x1409e4eu);
lookup[159]=uint4(0x1443c1du,0x1487a23u,0x8ca253u,0x154a83du);
lookup[160]=uint4(0x160ae56u,0x138b459u,0x174b85bu,0x1702203u);
lookup[161]=uint4(0x443008u,0x60bc0cu,0x180405fu,0x1884661u);
lookup[162]=uint4(0x8cc263u,0x98ca64u,0x1806c23u,0x1984661u);
lookup[163]=uint4(0x8cc263u,0x98ca67u,0x1a06c23u,0x1984669u);
lookup[164]=uint4(0x8cd26au,0x50946bu,0x15c4c26u,0x15cda6cu);
lookup[165]=uint4(0x1b4dc4fu,0x1bc9e57u,0x1c8e270u,0xd07673u);
lookup[166]=uint4(0x1d45a74u,0x1dca276u,0x160f005u,0x1e80879u);
lookup[167]=uint4(0x14f613u,0x1f0f005u,0xf4fc7du,0x140a7fu);
lookup[168]=uint4(0x1f0f005u,0x1e47a80u,0x14f60eu,0x2040a05u);
lookup[169]=uint4(0x20d0404u,0x14f613u,0x2100a05u,0x218f085u);
lookup[170]=uint4(0x14f687u,0x160f005u,0x2291288u,0x140a7fu);
lookup[171]=uint4(0x218f005u,0x210f687u,0x140a85u,0x2040a05u);
lookup[172]=uint4(0x235188bu,0x14f60eu,0x2100a05u,0x2411e8eu);
lookup[173]=uint4(0x140a85u,0x218f005u,0x2192287u,0x14f687u);
lookup[174]=uint4(0x218f005u,0x1e8fc92u,0x14f613u,0x1f0f005u);
lookup[175]=uint4(0x24cfc7du,0x14f687u,0x1f0f005u,0x2510480u);
lookup[176]=uint4(0x14f687u,0x218f005u,0x20d0495u,0x14f613u);
lookup[177]=uint4(0x218f005u,0x2612e96u,0x14f613u,0x1f0f005u);
lookup[178]=uint4(0x1e8fc7du,0x14f613u,0x1f0f005u,0x2692e99u);
lookup[179]=uint4(0x14f687u,0x1f0f005u,0x20d0480u,0x14f613u);
lookup[180]=uint4(0x2100a05u,0x271368eu,0x14f687u,0x274f005u);
lookup[181]=uint4(0x27d129eu,0x140aa0u,0x218f005u,0x24144a1u);
lookup[182]=uint4(0x140a85u,0x28c0a05u,0x29518a4u,0x14f6a6u);
lookup[183]=uint4(0x23d4e05u,0x28146a8u,0x140a05u,0x2a4f284u);
lookup[184]=uint4(0x15508fu,0x23d4e05u,0x214f2aau,0x140a05u);
lookup[185]=uint4(0x2ad0a81u,0x14f60eu,0x395605u,0x215027bu);
lookup[186]=uint4(0x140a05u,0x2b55881u,0x14f68cu,0x115605u);
lookup[187]=uint4(0x2155eaeu,0x140a05u,0x2c560a3u,0x1550a2u);
lookup[188]=uint4(0x26d4e05u,0x28166b2u,0x140a05u,0x255881u);
lookup[189]=uint4(0x15683du,0x115605u,0x1fd6aaeu,0x140a05u);
lookup[190]=uint4(0x26936b6u,0x14f687u,0x2040a05u,0x2e144b7u);
lookup[191]=uint4(0x140a05u,0x2e936b9u,0x140a7fu,0x160f005u);
lookup[192]=uint4(0x1fcb088u,0x140a05u,0x2291278u,0x140a7fu);
lookup[193]=uint4(0x274f005u,0x2ecb09eu,0x140a05u,0x27d12a7u);
lookup[194]=uint4(0x140aa0u,0x218f005u,0x2e144a1u,0x140a05u);
lookup[195]=uint4(0x27136b9u,0x14f687u,0x2100a05u,0x2e11e8eu);
lookup[196]=uint4(0x140a05u,0x2411eb9u,0x140a85u,0x1e50205u);
lookup[197]=uint4(0x140a7fu,0x2a11ea7u,0x2040a05u,0x11c0a7fu);
lookup[198]=uint4(0x2f0f43du,0x1655c47u,0x2c42850u,0x517a0du);
lookup[199]=uint4(0x2f96e04u,0x1100bfu,0x358014u,0x3042809u);
lookup[200]=uint4(0x11d6459u,0xf574c2u,0x3118647u,0x31d8cc5u);
lookup[201]=uint4(0x3241ac8u,0x1e00a40u,0x32d9458u,0x1e08eccu);
lookup[202]=uint4(0x3359458u,0x159eceu,0x355881u,0x15a2d0u);
lookup[203]=uint4(0x26d5281u,0x15a6d2u,0x2a91ea7u,0x11d98cbu);
lookup[204]=uint4(0x2d53a78u,0x33d9ccdu,0x2b10205u,0x355a8adu);
lookup[205]=uint4(0x2a50205u,0x35dac8fu,0x23d4e05u,0x360f2aau);
lookup[206]=uint4(0x274f047u,0x364f2b5u,0x2c482dau,0x82cb7u);
lookup[207]=uint4(0x2e42841u,0x602edbu,0x3700a14u,0x37dbcddu);
lookup[208]=uint4(0x3808e05u,0x299c4e1u,0x1047c0fu,0x5942e3u);
lookup[209]=uint4(0x508202u,0x395c8b9u,0x1428e6u,0x39dbadcu);
lookup[210]=uint4(0x11c0ae8u,0x3a9d2e0u,0xf81ea6u,0x3b1d641u);
lookup[211]=uint4(0x10404dbu,0x3917214u,0x51dcedu,0x1f9e0efu);
lookup[212]=uint4(0x15683du,0x2a9e4f1u,0x150a79u,0x3d5e8f3u);
lookup[213]=uint4(0x150af6u,0x3e1ee14u,0x2d07a09u,0x3c1de05u);
lookup[214]=uint4(0x2ed5c7eu,0x3c9e205u,0x28196aau,0x3e9f205u);
lookup[215]=uint4(0x215eccbu,0x3ec2805u,0xf412cdu,0x3f00ab4u);
lookup[216]=uint4(0x2b808fdu,0x3f80abbu,0x32d94ffu,0x1040aa0u);
lookup[217]=uint4(0x404f900u,0x508302u,0x1dd5c05u,0x160903u);
lookup[218]=uint4(0x41a0a47u,0x11d5107u,0x13e103eu,0xfa1254u);
lookup[219]=uint4(0x1f20041u,0x432170au,0x4340a14u,0x4121f0eu);
lookup[220]=uint4(0x4408e05u,0x2ee2511u,0x44c7c47u,0x2e93f14u);
lookup[221]=uint4(0x400823eu,0x45a2a7cu,0x14290cu,0x43e3117u);
lookup[222]=uint4(0x140b04u,0x34936a7u,0x1e00ad3u,0x34e3289u);
lookup[223]=uint4(0x115605u,0x15a71au,0x3591ea7u,0x29c0ad7u);
lookup[224]=uint4(0x472369bu,0x4756e14u,0x502880u,0x2023cb1u);
lookup[225]=uint4(0x2dc2814u,0x50131fu,0x2656e14u,0x502895u);
lookup[226]=uint4(0x2014320u,0x485de14u,0x1550a2u,0xf644efu);
lookup[227]=uint4(0x3bc0ab4u,0x1ed18f0u,0x4924605u,0x1550a2u);
lookup[228]=uint4(0x23e4afcu,0x11c0aa8u,0x2ea4c7au,0x1e88e47u);
lookup[229]=uint4(0x11d6527u,0x1515c47u,0x11c8ebau,0x2e93093u);
lookup[230]=uint4(0x1e88e47u,0x11e509cu,0x1e50205u,0x2dc2929u);
lookup[231]=uint4(0x4a82880u,0x14fe79u,0x2e8f447u,0x29c0a47u);
lookup[232]=uint4(0x381a32bu,0x4b4312cu,0x1576f4u,0x4b8dc3eu);
lookup[233]=uint4(0x2040a3eu,0x4bc8329u,0x1fe5530u,0x4ca6205u);
lookup[234]=uint4(0x3eu,0x8183c0u,0xa212fu,0x2205c40au);
lookup[235]=uint4(0x2205c40bu,0x19854401u,0x1985b30bu,0x1980b30bu);
lookup[236]=uint4(0x1105a20au,0x1105a20bu,0x33002201u,0x32806600u);
lookup[237]=uint4(0x2b006500u,0x2a005600u,0x22004500u,0x19803301u);
lookup[238]=uint4(0x1985b30au,0x11002201u,0x1105a20au,0x2a004500u);
lookup[239]=uint4(0x2a00c50au,0x29803500u,0x2980b50au,0x21803400u);
lookup[240]=uint4(0x2180b40au,0x29002500u,0x2900a50au,0x21002400u);
lookup[241]=uint4(0x2100a40au,0x0u,0x51u,0x17u);
lookup[242]=uint4(0x311u,0x111u,0x11u,0x211u);
lookup[243]=uint4(0x222u,0x221u,0x112u,0x121u);
lookup[244]=uint4(0x122u,0x411u,0x611u,0x233u);
lookup[245]=uint4(0x133u,0x100u,0x143u,0x200u);
lookup[246]=uint4(0x6310400u,0x8421063u,0x8421084u,0x8421084u);
lookup[247]=uint4(0x6529484u,0x8741cc3u,0x16b59149u,0x1a42118cu);
lookup[248]=uint4(0x1c632c8du,0x1ce739ceu,0x1ce739ceu,0x1ef7bdceu);
lookup[249]=uint4(0x1ef7bdefu,0x1cf7bdefu,0x1ce739ceu,0x1ee739ceu);
lookup[250]=uint4(0x1ef7bdefu,0x2108420fu,0xc6318d1u,0xc6318c6u);
lookup[251]=uint4(0x84318c6u,0x8421084u,0x8421084u,0x8421084u);
lookup[252]=uint4(0x8421084u,0x8421084u,0x8491084u,0x84u);
lookup[253]=uint4(0x0u,0x60000u,0x182u,0x80000u);
lookup[254]=uint4(0x20002u,0x30000u,0x10001u,0x3u);
lookup[255]=uint4(0x20000u,0x10000u,0x1u,0x2u);
lookup[256]=uint4(0x30002u,0x30001u,0x10003u,0x20003u);
lookup[257]=uint4(0x8020u,0x88000u,0x105008u,0x158000u);
lookup[258]=uint4(0x1d8000u,0x25a400u,0x2f8020u,0x378000u);
lookup[259]=uint4(0x3fa410u,0x498020u,0x518000u,0x598000u);
lookup[260]=uint4(0x61a410u,0x6b8000u,0x738000u,0x7ba208u);
lookup[261]=uint4(0x858000u,0x8d8008u,0x958000u,0x9da208u);
lookup[262]=uint4(0xa78000u,0xaf8000u,0xb78008u,0xbf8000u);
lookup[263]=uint4(0xc78000u,0xcf8000u,0xd78000u,0xdf8000u);
lookup[264]=uint4(0xe78000u,0xef8000u,0xf78000u,0xff8000u);
lookup[265]=uint4(0x107a400u,0x1118108u,0x1198108u,0x121a000u);
lookup[266]=uint4(0x12b5088u,0x130a000u,0x13aa010u,0x144a010u);
lookup[267]=uint4(0x14e8000u,0x1568000u,0x15e8000u,0x1668000u);
lookup[268]=uint4(0x16e8000u,0x1768000u,0x17e8000u,0x1868000u);
lookup[269]=uint4(0x18e8000u,0x1968000u,0x19e8000u,0x1a68000u);
lookup[270]=uint4(0x1ae8020u,0x1b68000u,0x1be8000u,0x1c68000u);
lookup[271]=uint4(0x1ce8024u,0x1d68000u,0x1de8008u,0x1e68000u);
lookup[272]=uint4(0x1ee8010u,0x1f68020u,0x905u,0x115u);
lookup[273]=uint4(0x911u,0x116u,0x907u,0x10bu);
lookup[274]=uint4(0xa04u,0x108u,0xa05u,0x109u);
lookup[275]=uint4(0xa06u,0x10au,0xc05u,0x706u);
lookup[276]=uint4(0xc07u,0x906u,0x904u,0xa07u);
lookup[277]=uint4(0x705u,0x10cu,0x10du,0xb07u);
lookup[278]=uint4(0x604u,0x910u,0x114u,0x112u);
lookup[279]=uint4(0x205u,0xb06u,0x707u,0xb04u);
lookup[280]=uint4(0x113u,0x606u,0x704u,0x504u);
lookup[281]=uint4(0x506u,0xb05u,0x10eu,0x10fu);
lookup[282]=uint4(0x207u,0x206u,0x40c2040u,0x9207185u);
lookup[283]=uint4(0x61442cau,0xb349307u,0xb3c920eu,0x81d0144u);
lookup[284]=uint4(0x544b3c9u,0x144d21c6u,0x554b349u,0xa6171d6u);
lookup[285]=uint4(0x1940510bu,0x42ca248u,0x13687185u,0x1c2db254u);
lookup[286]=uint4(0x1e5c7745u,0x101510c2u,0xb289219u,0x81c6144u);
lookup[287]=uint4(0x544b289u,0x144da1d0u,0x570b6c9u,0xa2481ddu);
lookup[288]=uint4(0x740544bu,0x42ca248u,0x13487185u,0x152df254u);
lookup[289]=uint4(0x9007805u,0x61512cau,0xb6c9487u,0x1e14dcu);
lookup[290]=uint4(0x544b289u,0x144d21c6u,0x554b7c9u,0xa2401e0u);
lookup[291]=uint4(0x718544bu,0x112cf248u,0x9487185u,0x214dc2dbu);
lookup[292]=uint4(0xb3c9207u,0x81c6151u,0x510b289u,0xa2481c6u);
lookup[293]=uint4(0x718510bu,0x42ca248u,0x9207185u,0x61512cfu);
lookup[294]=uint4(0xb289007u,0x81c6151u,0x510b289u,0xf2481c6u);
lookup[295]=uint4(0x718544bu,0x112cf248u,0x13487185u,0x152cd254u);
lookup[296]=uint4(0x9487585u,0x1d15c522u,0x14889487u,0x231dd15cu);
lookup[297]=uint4(0x2470b349u,0xc1d6165u,0x231e014eu,0x2470b7c9u);
lookup[298]=uint4(0x121e0165u,0x2498b6c9u,0x121dd165u,0x2498b6c9u);
lookup[299]=uint4(0x81dd165u,0x544b289u,0xa2481d0u,0x740544bu);
lookup[300]=uint4(0x112ca248u,0x9207405u,0x101512cau,0xb289207u);
lookup[301]=uint4(0x81d0151u,0x544b289u,0xa2401d0u,0x718544bu);
lookup[302]=uint4(0x112ca240u,0x9007185u,0x61512cau,0xb289007u);
lookup[303]=uint4(0x81c6151u,0x544b3c9u,0xf2481c6u,0x718544bu);
lookup[304]=uint4(0x40c2797u,0x24219405u,0x61442e7u,0xb289007u);
lookup[305]=uint4(0x231c6144u,0x510b9e4u,0x20401d0u,0x7185443u);
lookup[306]=uint4(0x112e7908u,0x9207405u,0x61442cfu,0xb289207u);
lookup[307]=uint4(0x81d0144u,0x544b3c9u,0xa6171d0u,0x1940544bu);
lookup[308]=uint4(0x608080u,0x20c101u,0xa14202u,0x1220386u);
lookup[309]=uint4(0x20c101u,0xa14502u,0x1c3460bu,0x183868cu);
lookup[310]=uint4(0x1e3070du,0x2420890u,0x2224411u,0xa14982u);
lookup[311]=uint4(0x2a50390u,0x1044b08u,0xa14b89u,0x3668c98u);
lookup[312]=uint4(0x3a70d19u,0x4280f9eu,0x4a911a2u,0x4695223u);
lookup[313]=uint4(0xa15324u,0x12a08a7u,0x20c111u,0xa14202u);
lookup[314]=uint4(0x58ad529u,0xabd72du,0xa14285u,0x46951b0u);
lookup[315]=uint4(0x488d8a4u,0xa15325u,0x24208a7u,0x2224411u);
lookup[316]=uint4(0xa14502u,0x1220886u,0x6444411u,0xa14989u);
lookup[317]=uint4(0x56b5529u,0xabd733u,0xa14285u,0x2a508a7u);
lookup[318]=uint4(0x5045ab4u,0xa14989u,0x24208b6u,0x2224411u);
lookup[319]=uint4(0xa15b82u,0x3e79cb8u,0x1839d1du,0x763070du);
lookup[320]=uint4(0x608086u,0x6a44481u,0xa15b89u,0x7cf5e29u);
lookup[321]=uint4(0xb01fbcu,0xa14285u,0x22240c1u,0x1044b08u);
lookup[322]=uint4(0xa15b89u,0x3e79cb8u,0x1839d1du,0x843070du);
lookup[323]=uint4(0x6080c1u,0x6a44101u,0xa14209u,0x12d4390u);
lookup[324]=uint4(0x1044488u,0xa14209u,0x890de29u,0xb01fc5u);
lookup[325]=uint4(0xa14285u,0x24d4890u,0x6854a34u,0xa15b89u);
lookup[326]=uint4(0x1220386u,0x20c101u,0xa14b82u,0x24208a7u);
lookup[327]=uint4(0x2224411u,0xa14b82u,0x12a0886u,0x20c111u);
lookup[328]=uint4(0xa15b82u,0x2a48890u,0x1044b34u,0xa15b89u);
lookup[329]=uint4(0x22240b6u,0x1044b08u,0xa15b89u,0x12203b6u);
lookup[330]=uint4(0x20c101u,0xa14202u,0x1220390u,0x6a44481u);
lookup[331]=uint4(0xa14209u,0x2420890u,0x8c54a11u,0xa15b89u);
lookup[332]=uint4(0x3668c8bu,0x3a70d19u,0x4280f9eu,0x9526447u);
lookup[333]=uint4(0xabdf48u,0xa14285u,0x792e447u,0xabdf3du);
lookup[334]=uint4(0xa14285u,0x1c34618u,0x9b3068cu,0x43427ceu);
lookup[335]=uint4(0xa94e951u,0xa5529d2u,0x774aa53u,0x9f3aab8u);
lookup[336]=uint4(0x366ab4du,0x846cd19u,0xb362ba9u,0xabeddau);
lookup[337]=uint4(0xa14285u,0xb572ba9u,0xabedd8u,0xa14285u);
lookup[338]=uint4(0x24208b6u,0x8c54411u,0xa14989u,0x1220386u);
lookup[339]=uint4(0x6a44481u,0xa14989u,0x12a0886u,0x6a44111u);
lookup[340]=uint4(0xa14989u,0x2a488a7u,0x1044b34u,0xa14989u);
lookup[341]=uint4(0x2a503b6u,0x1044b08u,0xa14989u,0x24208a7u);
lookup[342]=uint4(0x8c54a11u,0xa14989u,0x22240a7u,0x1044b08u);
lookup[343]=uint4(0xa14b89u,0x608086u,0x6a44101u,0xa14b89u);
lookup[344]=uint4(0x6080b6u,0x6a44101u,0xa14209u,0x6080a7u);
lookup[345]=uint4(0x6a44481u,0xa14209u,0x12a0890u,0x6a44111u);
lookup[346]=uint4(0xa14209u,0x2420890u,0x8c54411u,0xa14b89u);
lookup[347]=uint4(0x4a911b0u,0x4695223u,0xa15324u,0x6080ddu);
lookup[348]=uint4(0x20c101u,0xa14202u,0x608086u,0x20c101u);
lookup[349]=uint4(0xa14202u,0x24208deu,0x2224411u,0xa14982u);
lookup[350]=uint4(0x2224080u,0x1044b08u,0xa14209u,0x22240ddu);
lookup[351]=uint4(0x1044b08u,0xa14989u,0x2420890u,0x2224411u);
lookup[352]=uint4(0xa14202u,0x2420886u,0x2224411u,0xa14982u);
lookup[353]=uint4(0xe50890u,0x6855ab4u,0xa14989u,0x46951a2u);
lookup[354]=uint4(0x488d8a4u,0xa15325u,0x1500203u,0x1100203u);
lookup[355]=uint4(0x1600203u,0x0u,0x520201u,0x710201u);
lookup[356]=uint4(0x510201u,0x720201u,0x500201u,0x700201u);
lookup[357]=uint4(0x800201u,0x400201u,0x420201u,0x430601u);
lookup[358]=uint4(0x410201u,0xb00201u,0x900201u,0x610201u);
lookup[359]=uint4(0x600201u,0x620201u,0x630601u,0xa00201u);
lookup[360]=uint4(0x530601u,0x1u,0x730601u,0xd00201u);
lookup[361]=uint4(0xc00201u,0x1400203u,0x1000203u,0x1200203u);
lookup[362]=uint4(0x1300203u,0xe00201u,0xf00201u,0x1041040u);
lookup[363]=uint4(0x2041041u,0x30c40c3u,0x30c30c3u,0x60c3143u);
lookup[364]=uint4(0x30c30c3u,0x31c30c3u,0x30c3203u,0x30c30c3u);
lookup[365]=uint4(0xb2830c9u,0xe30b34cu,0x30cf38bu,0x30c30c3u);
lookup[366]=uint4(0x30c30c3u,0x124500c3u,0x134544d1u,0x160c3552u);
lookup[367]=uint4(0x30c30c3u,0x31430c3u,0x30c3103u,0x30c30c3u);
lookup[368]=uint4(0x31830c7u,0x30c30c3u,0x30c90c3u,0xb38c2cau);
lookup[369]=uint4(0xf38d2ccu,0x144500c3u,0x35524d2u,0x60c30c3u);
lookup[370]=uint4(0x30c30c3u,0x30c30c5u,0x30c3203u,0x30c70c3u);
lookup[371]=uint4(0x31030c3u,0x90c30c3u,0x30c30c3u,0x175d75c8u);
lookup[372]=uint4(0x30c3257u,0x134500c3u,0x11493452u,0x80c3553u);
lookup[373]=uint4(0x30c30c3u,0x31430c3u,0x30c3583u,0x30c30c3u);
lookup[374]=uint4(0xc2830c9u,0xb38c2ceu,0x30cf38cu,0x30c30c4u);
lookup[375]=uint4(0x90c30c3u,0x30c60c3u,0x30c30c3u,0x60c3143u);
lookup[376]=uint4(0x30c30c3u,0x36030c3u,0xe34b283u,0xe30b38bu);
lookup[377]=uint4(0x114030cfu,0x15494452u,0x30c30c3u,0x30c30c8u);
lookup[378]=uint4(0x30c3143u,0x30c40c3u,0x31c30c3u,0x60c30c3u);
lookup[379]=uint4(0x30c30c3u,0x30c30c9u,0x30c3643u,0x30c90c3u);
lookup[380]=uint4(0x35c30c3u,0x50c30c3u,0x30c30c3u,0x30c30d7u);
lookup[381]=uint4(0x30c31c3u,0x30d70c3u,0x32430c3u,0x1a0c30c3u);
lookup[382]=uint4(0x30c30c3u,0x30c30c5u,0xb38c283u,0x30cf38cu);
lookup[383]=uint4(0x116c30c3u,0x11513452u,0x30d5493u,0x30c30dcu);
lookup[384]=uint4(0x50c30c3u,0x30dc0c3u,0x30c30c3u,0x1c0c31c3u);
lookup[385]=uint4(0x30c30c3u,0x32430c3u,0xb38c743u,0xe30b38cu);
lookup[386]=uint4(0x114030cfu,0x124d1493u,0x30d5513u,0x30c30d6u);
lookup[387]=uint4(0x70c30c3u,0x134500c3u,0x11493452u,0x19551493u);
lookup[388]=uint4(0x30c30c3u,0x30c30c3u,0x30c35c5u,0x30c30c3u);
lookup[389]=uint4(0x35c90c3u,0x30c30c3u,0x50c30c3u,0x30c30d7u);
lookup[390]=uint4(0x30c30c3u,0x30da603u,0x30c30c3u,0xa2430c3u);
lookup[391]=uint4(0xb38c2ceu,0xe30b38cu,0x104178fu,0x1041041u);
lookup[392]=uint4(0x37030c2u,0x30c30c3u,0x30d80c3u,0x30c30d6u);
lookup[393]=uint4(0x180c30c3u,0x30d70c3u,0x30c30c3u,0x81c30c3u);
lookup[394]=uint4(0x30c30c3u,0x31c30c3u,0x30c3103u,0x30c30c3u);
lookup[395]=uint4(0x114030d8u,0x11491493u,0x30d5494u,0xc2cc34au);
lookup[396]=uint4(0xf38c2ceu,0x134500c3u,0x3553452u,0x190c30c3u);
lookup[397]=uint4(0x30c30c3u,0x30c30c5u,0x30c3683u,0x30c70c3u);
lookup[398]=uint4(0xb2830c3u,0xf38b38du,0x30c30c3u,0x30c30c8u);
lookup[399]=uint4(0x30c30c3u,0x30d6143u,0x30c30c3u,0x61c30c3u);
lookup[400]=uint4(0x30c30c3u,0x30c30c3u,0x30c3189u,0x30c30c3u);
lookup[401]=uint4(0xe2870c3u,0x1768e30bu,0x55d75d7u,0x13494450u);
lookup[402]=uint4(0x15493452u,0xc2ca0c3u,0x33ce34bu,0x40c30c3u);
lookup[403]=uint4(0x30c30c3u,0x30c30c3u,0x30c3207u,0x30c30c3u);
lookup[404]=uint4(0x35890c3u,0x30c30c3u,0x50c30c3u,0x30c30c8u);
lookup[405]=uint4(0x180c30c3u,0x134500c3u,0x175d9452u,0x81575d7u);
lookup[406]=uint4(0x30c30c3u,0x30c30c3u,0x30c3587u,0x30c30c3u);
lookup[407]=uint4(0x31890c3u,0x30c30c3u,0x50c30c3u,0x30c30c4u);
lookup[408]=uint4(0x30c30c3u,0x30c4243u,0x37c30c3u,0x60c30c3u);
lookup[409]=uint4(0x30c30c3u,0x30c30d7u,0x30c3203u,0x30d70c3u);
lookup[410]=uint4(0x31030c3u,0x170c30c3u,0x30c30c3u,0x30c30c6u);
lookup[411]=uint4(0x30c3803u,0x175c80c3u,0x31575d7u,0x60c30c3u);
lookup[412]=uint4(0x30c30c3u,0x30c30c7u,0x30c3203u,0x30c90c3u);
lookup[413]=uint4(0x31030c3u,0x50c30c3u,0x30c30c3u,0x30c30c6u);
lookup[414]=uint4(0x30c37c3u,0x30c80c3u,0x38030c3u,0x80c30c3u);
lookup[415]=uint4(0x30c30c3u,0x30c30c3u,0x30c359fu,0x30c30c3u);
lookup[416]=uint4(0x31970c3u,0x30c30c3u,0x170c30c3u,0x30c30c8u);
lookup[417]=uint4(0x30c30c3u,0x30c65c3u,0x30c30c3u,0x48030c3u);
lookup[418]=uint4(0x30c30c3u,0x30c30c3u,0x175d7197u,0x117d75d7u);
lookup[419]=uint4(0x171030d5u,0x175d75d7u,0x30d545fu,0x1u);
lookup[420]=uint4(0x0u,0xffffffffu,0x64u,0x0u);
lookup[421]=uint4(0x1u,0xffffffffu,0x84u,0x6c9b54e4u);
lookup[422]=uint4(0x0u,0x13973925u,0x111f25b6u,0x1007u);
lookup[423]=uint4(0xffffffffu,0x0u,0x1u,0x2894u);
lookup[424]=uint4(0x0u,0xffffffffu,0x1u,0x9924u);
 // Factors for skipped permutations of 4, 8, ... 100 positions.
 lookup[988]=uint4(0xeea0f793u,0x5a0cc847u,0xd7e63576u,0x172373c5u);
 lookup[989]=uint4(0x34394261u,0x2166f67fu,0x50155d6du,0x2aed0d80u);
 lookup[990]=uint4(0xd2d49713u,0x63dcb571u,0xef6caddeu,0xcb1eb3du);
 lookup[991]=uint4(0x57227b33u,0x48fb4dafu,0xaefa29a8u,0x3141ecebu);
 lookup[992]=uint4(0xc8d7466du,0x3562092bu,0x7ffd02abu,0x1b6208d6u);
 lookup[993]=uint4(0x834bdf4du,0x24da7601u,0x585b989fu,0x1dfbfcf2u);
 lookup[994]=uint4(0x1d823353u,0x1e6643a2u,0x48e25efeu,0xd6c39ddu);
 lookup[995]=uint4(0x78121dbfu,0x63d16823u,0xef519505u,0x1699a0e6u);
 lookup[996]=uint4(0x769467bdu,0x29400efau,0x62e645e9u,0x47d78b70u);
 lookup[997]=uint4(0xeab09d7au,0x64c683b3u,0xf19d3d78u,0x4f4cd022u);
 lookup[998]=uint4(0x9b594728u,0x85348deu,0x13f5dccbu,0x1ff22ef1u);
 lookup[999]=uint4(0x6d2ae05du,0x36eabcbeu,0x83aa882fu,0x63fba432u);
 lookup[1000]=uint4(0xb8acabffu,0x15c21d7au,0x342aa1d3u,0x11a574a0u);
 lookup[1001]=uint4(0xe0e26cc7u,0xd41c8u,0x1fc8c5u,0xd201d2eu);
 lookup[1002]=uint4(0xf640f6eu,0x121d6c4au,0x2b6e74a4u,0x62f00d3au);
 lookup[1003]=uint4(0xb420b640u,0x193830a3u,0x3c770a91u,0x6e04abu);
 lookup[1004]=uint4(0x196d5ac6u,0x5c5a155du,0xdd6b1684u,0x6742c732u);
 lookup[1005]=uint4(0x41746dc8u,0x4044508du,0x9a154127u,0x30495ac5u);
 lookup[1006]=uint4(0x3f57a3bu,0x1f985897u,0x4bc037bfu,0x65f52440u);
 lookup[1007]=uint4(0x523067f9u,0x621755a5u,0xeb2db10du,0x5261d8f8u);
 lookup[1008]=uint4(0x3b0866bcu,0x1f4c4533u,0x4b09d285u,0x11309663u);
 lookup[1009]=uint4(0x531a1138u,0x2e6dfca1u,0x6f5140cfu,0x1f04c1edu);
 lookup[1010]=uint4(0x9444001cu,0x26f230c1u,0x5d6008e0u,0x171f2bbcu);
 lookup[1011]=uint4(0x3760afa4u,0x25a58c09u,0x5a428157u,0x4a2837b1u);
 lookup[1012]=uint4(0x4c721bfdu,0x39dd067fu,0x8abaf9cbu,0x1d0bb2c6u);
}
static uint regionFlags;
static uint2 fieldRng;
uint advanceRng(){return roll(fieldRng);}
void skipRng(uint n){LOOP for(uint i=0;i<n;i+=stepOnce)advanceRng();}
// Map RNG state is x + y*B, with B=2^32. A draw sends it to a*x+y.
// To skip d draws, use x*a^(d-1) + y*a^(d-2) and then fold the low
// limb once. The high value is below 2*(a*B-1) before each correction.
uint2 addState(uint2 s,uint2 t){
 uint lo=s.x+t.x;
 uint hi=s.y+t.y+uint(lo<s.x);
 if(hi>=0x6ac690c5u||(hi==0x6ac690c4u&&lo==0xffffffffu)){
  lo++;hi=hi-0x6ac690c5u+uint(!lo);
 }
 return uint2(lo,hi);
}
void skipSwaps(uint n){
 uint a=0x6ac690c5u;
 if(n>=4){
  uint4 f=lookup[987+(n>>2)];
  uint x=fieldRng.x,y=fieldRng.y;
  uint l=x*f.x,m=y*f.z;
  uint2 high=addState(uint2(x*f.y,hiProduct(x,f.y)),uint2(y*f.w,hiProduct(y,f.w)));
  high=addState(high,uint2(hiProduct(x,f.x),0));
  high=addState(high,uint2(hiProduct(y,f.z)+uint(l+m<l),0));
  fieldRng=addState(high,uint2((l+m)*a,hiProduct(l+m,a)));
 }
 LOOP for(uint k=0;k<(n&3);k+=stepOnce){advanceRng();advanceRng();}
}
static int W,H;
bool inMap(int x,int y){return uint(x)<uint(W) && uint(y)<uint(H);}
uint readCell(int x,int y){int i=W*y+x;if(!inMap(x,y))return 0;return WORK_AT(i).x;}
bool isFree(int x,int y){return (readCell(x,y)&0x1b81u)==0;}
uint tileDef(uint c){return (c>>20)&255;}
uint tileFile(uint c){return (c>>16)&15;}
uint getRotation(uint d){return (WORK_AT(100+(d>>3)).x>>(4*(d&7)))&15;}
void setRotation(uint d,uint v){
    uint shift=4*(d&7);
    WORK_AT(100+(d>>3)).x=(WORK_AT(100+(d>>3)).x&~(15u<<shift))|(v<<shift);
}
void setupField(){
 W=span.x/40;H=span.y/40;
 uint tag=bInfo(board),num=(tag>>12)&15,off=tag>>16;regionFlags=tag&2047;
 UNROLL for(uint j=0;j<21;j++)WORK_AT(100+(j)).x=0xffffffffu;
 LOOP for(uint k=0;k<num;k+=stepOnce){
  uint r=bOrder(off+k),d=r&255,files=max(1u,presetInfo(d)>>8);
  uint raw=advanceRng()%max(1u,files);setRotation(d,raw);
  WORK_AT(221+(k)).x=(raw+(r>>8))%max(1u,files);
 }
 LOOP for(int y=0;y<H;y+=int(stepOnce)){
  uint row=bRow(board*12+y);
  LOOP for(int x=0;x<W;x+=int(stepOnce)){
   uint z=bCell(row*12+x),def=z>>20,file=(z>>16)&15;
   if(def>=4&&def<=7&&file<3)z=(z&0xfff0ffffu)|(((file+getRotation(def))%3)<<16);
   WORK_AT(0+(W*y+x)).x=z;
  }
 }
 LOOP for(uint k=0;k<num;k+=stepOnce){uint r=bOrder(off+k);setRotation(r&255,WORK_AT(221+(k)).x);}
}
// Verified fixed footprints. The single-file choices must still take the
// initial rotation draw; later placements reuse the same rotation slot.
void stamp(int x,int y,uint d,uint file){
 if(!inMap(x,y))return;
 int i=W*y+x;
 WORK_AT(i).x=(WORK_AT(i).x&65535u)|0x200u|((file&15)<<16)|(d<<20);
}
void rotateStamp(int x,int y,uint d){
 uint mask=(d==51||d==52)?1:0;
 uint f=getRotation(d);
 if(f==15)f=advanceRng();
 f=(f+1)&mask;setRotation(d,f);
 stamp(x,y,d,f);
}
void placeExit(int x,int y,uint d){
 rotateStamp(x,y,d);
 if(d==50){
  stamp(x+1,y,0,0);stamp(x,y+1,0,0);stamp(x+1,y+1,0,0);
 }
}
void stampStrip(int x,int y,uint d,uint f){
 LOOP for(int k=0;k<(d==3?7:5);k+=int(stepOnce))
  stamp(x+(d==3?k:0),y+(d==2?k:0),k==0?d:0,f);
}
bool fitsAt(int x,int y,uint d,int margin){
    int w=(d==50?2:1)+2*margin,h=w;
    x-=margin;y-=margin;
    if(x<0||y<0||x+w>W||y+h>H)return false;
    LOOP for(int j=0;j<h;j+=int(stepOnce))LOOP for(int i=0;i<w;i+=int(stepOnce))if(!isFree(x+i,y+j))return false;
    return true;
}
// The same divisor is used for every swap. The reciprocal quotient can
// be one below the exact value, so correct the unsigned remainder once.
uint shuffleIndex(uint n,uint reciprocal){
    uint value=advanceRng();
    uint remainder=value-hiProduct(value,reciprocal)*n;
    return remainder>=n?remainder-n:remainder;
}
void swapRooms(uint n,uint reciprocal){
    uint x=121+shuffleIndex(n,reciprocal);
    uint y=121+shuffleIndex(n,reciprocal);
    uint old=WORK_AT(x).x;
    WORK_AT(x).x=WORK_AT(y).x;
    WORK_AT(y).x=old;
}
void shuffleRooms(uint n){
    uint reciprocal=0xffffffffu/n;
    // The scratch region has 100 entries. Every caller uses 1..100.
    LOOP for(uint i=0;i<n;i+=4){
        UNROLL for(uint j=0;j<4;j++)WORK_AT(121+i+j).x=i+j;
    }
    // Keep dependent swaps ordered, including repeated indices.
    uint i=0;
    LOOP for(;i+2u<=n;i+=2u){
        UNROLL for(uint j=0;j<2u;j++)swapRooms(n,reciprocal);
    }
    if(i<n)swapRooms(n,reciprocal);
}
int anywhere(uint d,int margin){
    shuffleRooms(64);
    LOOP for(uint k=0;k<64;k+=stepOnce){
        uint s=WORK_AT(121+(k)).x;int x=1+int(s&7),y=1+int(s>>3);
        if(fitsAt(x,y,d,margin)){placeExit(x,y,d);return int(s);}
    }
    return -1;
}
// borderSubs bounds the entire footprint. The 95039 substitution
// table contains only clears, preserved cells and 1x1 presets 4..23.
// test_destinations checks the full table, including every variant.
bool matchesSub(uint desc,uint start,int x,int y){
    uint n=desc>>16;
    LOOP for(uint i=0;i<n;i+=stepOnce){
        uint c=subChecks(start+i),want=c&255;
        int at=W*(y+int(c>>12))+x+int((c>>8)&15);
        uint cell=WORK_AT(at).x;
        if((cell&0x400) || (want!=68 && tileDef(cell)!=want-2))return false;
    }
    return true;
}
void applySub(uint group,int x,int y,uint variant){
    uint desc=subGroups(3*group),w=desc&15,h=(desc>>4)&15,at=subGroups(3*group+2)+variant*w*h;
    LOOP for(uint j=0;j<h;j+=stepOnce)LOOP for(uint i=0;i<w;i+=stepOnce){
        uint n=at+j*w+i,code=(subTiles(n>>2)>>(8*(n&3)))&255;
        int pos=W*(y+int(j))+x+int(i);
        if(code<2)WORK_AT(pos).x=code==1?0:0x100u;
        else if(code!=68){
            uint d=code-2;
            WORK_AT(pos).x=(WORK_AT(pos).x&65535u)|0x200u|(d<<20)|uint(d<16);
        }
    }
}
bool canUse(uint r,uint desc,uint checks,int x,int y){
 // Most placements cannot match the required edge or corner.
 if((desc>>16)&&!matchesSub(desc,checks,x,y))return false;
 int w=(r>>8)&15,h=(r>>12)&15,start=W*(y+int((r&255)/10))+x+int(r%256%10);
 LOOP for(int j=0;j<h;j+=int(stepOnce))LOOP for(int k=0;k<w;k+=int(stepOnce)){
  if((WORK_AT(0+(start+j*W+k)).x&0x1b81u)!=0)return false;
 }
 return true;
}
// A border pattern has a required corner (passes 0,2) or edge (3).
// Index the matching tile types in spare board components. An applied
// substitution can change the board, so invalidate before the next group.
// Each pass uses at most five consecutive anchor types. An anchor
// outside the indexed range must take the full search below.
uint firstTile(uint stage){return stage==0?18:stage==2?8:4;}
void indexBorder(uint stage){
 uint base=firstTile(stage);
 UNROLL for(uint j=0;j<5;j++)WORK_AT(base+j).y=0;
 LOOP for(int i=0;i<W*H;i+=int(stepOnce)){
  uint d=tileDef(WORK_AT(i).x);
  if(d-base<5u){
   WORK_AT(i).z=WORK_AT(d).y;
   WORK_AT(d).y=i+1;
  }
 }
}
// Return -1 for no matches, -2 when a permutation is needed. A single
// candidate suffices only in passes that stop at the first placement.
int borderPosition(uint stage,uint g,uint rectFree,uint desc,uint checks,int nx,int ny){
 // Choose a selective required cell in each of the four orientations.
 // Only a necessary match is used for indexing. Recheck every constraint.
 uint at=stage==0?((g%5==0||g%5==4)?(desc&15)-1:0):stage==2?((g&3)==3?0:(g&3)==1?4:2):0;
 if(at>=(desc>>16))return -2;
 uint check=subChecks(checks+at),tile=(check&255)-2;
 if(tile-firstTile(stage)>=5u)return -2;
 int found=-1;
 LOOP for(uint link=WORK_AT(tile).y;link;link=WORK_AT(link-1).z){
  int p=int(link-1),x=p%W-int((check>>8)&15),y=p/W-int(check>>12);
  if(x<0||x>=nx||y<0||y>=ny)continue;
  if(!canUse(rectFree,desc,checks,x,y))continue;
  if(stage==3||found>=0)return -2;
  found=y*nx+x;
 }
 return found;
}
// Pass 1 accepts only free rectangles. Combine the occupied
// columns across its rows, then test each possible start at once.
void blockedRows(){
 LOOP for(int y=0;y<H;y+=int(stepOnce)){
  uint blocked=0;
  LOOP for(int x=0;x<W;x+=int(stepOnce))
   if(!isFree(x,y))blocked|=1u<<x;
  WORK_AT(y).w=blocked;
 }
}
int freePosition(uint rectFree,uint desc,int nx,int ny){
 uint w=desc&15,h=(desc>>4)&15;
 if(w<4||w>6||(desc>>16)||(rectFree&255u)||w!=((rectFree>>8)&15)||h!=(rectFree>>12))return -2;
 int found=-1;
 LOOP for(int y=0;y<ny;y+=int(stepOnce)){
  uint blocked=0;
  LOOP for(uint j=0;j<h;j+=stepOnce)blocked|=WORK_AT(y+j).w;
  uint invalid=blocked|(blocked>>1)|(blocked>>2)|(blocked>>3);
  if(w>=5)invalid|=blocked>>4;
  if(w>=6)invalid|=blocked>>5;
  uint valid=~invalid&((1u<<nx)-1u);
  if(nx<=5&&ny<=5&&y==2&&area<39)valid&=~4u;
  if(valid){
   if(found>=0||(valid&(valid-1)))return -2;
   found=y*nx+firstbitlow(valid);
  }
 }
 return found;
}
void borderSubs(uint stage){
 if(stage==1)blockedRows();
 bool dirty=true;
 uint total=subCount(stage),first=0;
 if(stage==1)first=advanceRng()%max(1u,total);
 LOOP for(uint k=0;k<total;k+=stepOnce){
  uint g=subFirst(stage)+(k+first)%max(1u,total),desc=subGroups(3*g);
  int nx=W-int(desc&15)+((stage==1&&(regionFlags&12))?-1:1),ny=H+1-int((desc>>4)&15);
  int n=nx*ny;if(n<=0||nx<1||ny<1||n>100)continue;
  // 1 <= nx <= n <= 100. Rounding the reciprocal upward cannot
  // cross the next integer for any index in the permutation.
  uint reciprocal=(65535u+uint(nx))/uint(nx);
  uint rectFree=freeRect(g),checks=subGroups(3*g+1);
  int position=-2;
  if(stage==1)position=freePosition(rectFree,desc,nx,ny);
  else{
   if(dirty){indexBorder(stage);dirty=false;}
   position=borderPosition(stage,g,rectFree,desc,checks,nx,ny);
  }
  if(position==-2)shuffleRooms(n);
  else {
   // Each swap draws twice even when its order is immaterial.
   skipSwaps(n);
   if(position<0)continue;
  }
  bool found=false;
  // The final pass may place more than once. Test its mandatory
  // first tile against the current board before walking all checks.
  uint anchor=stage==3?subChecks(checks):0u;
  int delta=int((anchor>>8)&15)+W*int(anchor>>12);
  uint required=((anchor&255u)-2u)<<20;
  LOOP for(int i=0;i<n;i+=int(stepOnce)){
   uint s=position>=0?uint(position):WORK_AT(121+i).x;
   int x=int((s*reciprocal)>>16),y=int(s)-x*nx;
   if(stage==1&&nx<=5&&ny<=5&&x==2&&y==2&&area<39)continue;
   if(stage==3&&((WORK_AT(x*W+y+delta).x&0x0ff00400u)!=required))continue;
   if(position<0&&!canUse(rectFree,desc,checks,y,x))continue;
   uint variant=advanceRng()%max(1u,(desc>>8)&255);
   applySub(g,y,x,variant);found=true;dirty=true;
   if(stage!=3)break;
  }
  if(stage==1&&found)break;
 }
}
void moor(){
 int2 town;int2 sz;uint sh;
 // The center of the camp is implicit in the bridge endpoint and orientation.
 int2 bridge=moorBridge;int2 at;
 if(bridge.x==0||bridge.x==span.x)at=int2(bridge.x==0?-28:W*8+28,(bridge.y-(bridge.x==0?80:112))/5+20);
 else at=int2((bridge.x-152)/5+28,bridge.y==0?-20:H*8+20);
 int sx=int(advanceRng()%uint(W-2)),sy=int(advanceRng()%uint(H-2)),best=0;
 int2 choice=-1;
 LOOP for(int j=0;j<H-2;j+=int(stepOnce))LOOP for(int i=0;i<W-2;i+=int(stepOnce)){
  int x=1+(sx+i)%(W-2),y=1+(sy+j)%(H-2);
  if(!fitsAt(x,y,52,1))continue;
  int2 d=abs(int2(x,y)*8+4-at);
  int score=max(d.x,d.y)+min(d.x,d.y)/2;
  if(score>best){choice=int2(x,y);best=score;}
 }
 if(best>0)rotateStamp(choice.x,choice.y,52);
}
uint riverFile(uint cell,uint halfIndex){
    uint def=tileDef(cell);
    if(!def)return (cell&0x100)?0:3;
    if(def==7 && tileFile(cell)==3)return 3;
    if(def>=16)return 0;return (riverPair(def)>>(16*halfIndex))&65535u;
}
void river(int x){
    LOOP for(int y=0;y<H;y+=int(stepOnce))if((readCell(x,y)|readCell(x+1,y))&2)return;
    LOOP for(int y=0;y<H;y+=int(stepOnce)){
        stamp(x,y,26,int(riverFile(readCell(x,y),0)));
        stamp(x+1,y,27,int(riverFile(readCell(x+1,y),1)));
    }
    if(!(regionFlags&0x14))return;
    int row=int(advanceRng()%uint(H-2));
    LOOP for(int i=0;i<H-2;i+=int(stepOnce)){
        int y=((row+i)%(H-2))+1;
        if(!isFree(x-1,y)||(!(regionFlags&4)&&!isFree(x+2,y)))continue;
        if(tileFile(readCell(x,y))!=3||tileFile(readCell(x+1,y))!=3)continue;
        stamp(x,y,28,1);stamp(x+1,y,28,2+int((regionFlags&4)!=0));return;
    }
}
void features(){

    if((regionFlags&32) && !(regionFlags&64)){
        uint vertical=advanceRng()&1;
        LOOP for(int i=0;i<100;i+=int(stepOnce)){
            int x=vertical?i/10:i%10,y=vertical?i%10:i/10;
            uint d=tileDef(readCell(x,y));
            if(d!=16 && d!=17)continue;
            rotateStamp(x,y,d==16?25:24);regionFlags|=64;break;
        }
    }
    if((regionFlags&28) && !(regionFlags&64)){
        uint v=advanceRng()&3;
        rotateStamp((v&1)?3:W-((regionFlags&16)?4:5),(v&2)?3:H-4,area==2?52:51);regionFlags|=64;
    }
}
void transitions(){

    if(regionFlags&128)stampStrip(0,0,3,1);
    if(regionFlags&256)stampStrip(W-7,0,3,2);
    if(regionFlags&512)stampStrip(0,1,2,1);
    if(regionFlags&1024)stampStrip(0,H-6,2,1);
    if(!(regionFlags&64)){if(area==2)moor();else anywhere(51,1);regionFlags|=64;}
}
int heuristic(int dx,int dy){dx=abs(dx);dy=abs(dy);return min(dx,dy)+2*max(dx,dy);}
int direction(int x,int y,int gx,int gy){
    int dx=gx-x,dy=gy-y,a=clamp(dx,-2,2),b=clamp(dy,-2,2);
    if(abs(dx)>=2*abs(dy))b=dy<0?-1:dy&1;
    else if(abs(dy)>=2*abs(dx))a=dx<0?-1:dx&1;
    return int(idealDir(5*a+b+12))/2;
}
// The stock pathfinder is a depth-first, cost-bounded search. A search node has
// only one reusable child. The original 900-node pool therefore needs only
// the live path. The cost bound on this 10x10 board caps its depth below 64.
void roadPath(int sx,int sy,int gx,int gy){
 int first=heuristic(sx-gx,sy-gy);
 if(abs(sx-gx)+abs(sy-gy)<2){
  if(inMap(sx,sy))WORK_AT(0+(10*sy+sx)).x|=128;
  if(inMap(gx,gy))WORK_AT(0+(10*gy+gx)).x|=128;
  advanceRng();return;
 }
 int lower=first+first/2,depth=-1,bound=lower-5;
 bool back=false;
 LOOP for(uint guard=0;guard<8192;guard+=stepOnce){
  if(depth<0){
   bound+=5;if(bound>=lower+35)break;
   depth=0;WORK_AT(233+(0)).x=uint(sx+16)|(uint(sy+16)<<6);
   WORK_AT(297+(0)).x=uint(direction(sx,sy,gx,gy));
   if(inMap(sx,sy))WORK_AT(0+(10*sy+sx)).x|=0x80000000u;
   back=false;
  }
  uint pt=WORK_AT(233+(depth)).x,s=WORK_AT(297+(depth)).x;
  int x=int(pt&63)-16,y=int(pt>>6)-16,dir=int(s&3);
  if(!back&&x==gx&&y==gy){
   LOOP for(int j=0;j<=depth;j+=int(stepOnce)){
    uint a=WORK_AT(233+(j)).x;int ax=int(a&63)-16,ay=int(a>>6)-16;
    if(inMap(ax,ay))WORK_AT(0+(10*ay+ax)).x=(WORK_AT(0+(10*ay+ax)).x&0x7fffffffu)|128;
   }
   skipRng(1+2*uint(max(0,depth-1)));break;
  }
  int xx=x+int(directionsX(dir)),yy=y+int(directionsY(dir));
  bool goal=xx==gx&&yy==gy;
  if(!back&&depth<62&&(goal||(inMap(xx,yy)&&!(readCell(xx,yy)&0x80000200u)))&&2*(depth+1)+heuristic(xx-gx,yy-gy)<=bound){
   int aim=direction(xx,yy,gx,gy),next=((dir-aim)&3)*4;
   depth++;WORK_AT(233+(depth)).x=uint(xx+16)|(uint(yy+16)<<6);
   WORK_AT(297+(depth)).x=uint((int(turnStep(next))+aim)&3)|(uint(next)<<2)|128;
   if(inMap(xx,yy))WORK_AT(0+(10*yy+xx)).x|=0x80000000u;
  }else{
   uint next=((s>>2)&31)+1,tr=(s>>7)+1;
   WORK_AT(297+(depth)).x=((s+uint(int(turnStep(next))))&3)|(next<<2)|(tr<<7);
   back=tr==4;
   if(back){depth--;if(inMap(x,y))WORK_AT(0+(10*y+x)).x&=0x7fffffffu;}
  }
 }
}
int snapped(int cell,int plus,int minus,int dir){
    return (8*cell+3+(dir==plus?8:dir==minus?-8:0))/8;
}
void roads(){
    uint count=0;int sumX=0,sumY=0;
    LOOP for(int x=0;x<10;x+=int(stepOnce))LOOP for(int y=0;y<10;y+=int(stepOnce)){
        uint c=readCell(x,y),d=tileDef(c),f=tileFile(c);int dir=4;
        if(d>=4 && d<=7 && f==3)dir=(int(d)-1)&3;
        else if(d==24)dir=1;else if(d==25)dir=0;
        else if(d==28 && f==1 && x==8)dir=2;
        else if(d==51||d==52)dir=int(f!=0);
        if(dir!=4 && count<6){WORK_AT(361+(count++)).x=uint(x+16*y+256*dir);sumX+=8*x+3;sumY+=8*y+3;}
    }
    int bridgeX=-1,bridgeY=-1;
    if(regionFlags&16){
        LOOP for(int y=0;y<10 && bridgeX<0;y+=int(stepOnce))LOOP for(int x=1;x<9;x+=int(stepOnce)){
            uint c=readCell(x,y);if(tileDef(c)==28&&tileFile(c)==1){bridgeX=x;bridgeY=y;break;}
        }
    }
    int cx=count==1?5:sumX/int(max(1u,count)*8),cy=count==1?5:sumY/int(max(1u,count)*8);
    int hx=cx,hy=cy;bool found=false;
    if(bridgeX<0)LOOP for(int r=0;r<8&&!found;r+=int(stepOnce))LOOP for(int k=0;k<4;k+=int(stepOnce)){
        hx=cx+(k==0?-r:k==3?r:0);hy=cy+(k==1?r:k==2?-r:0);
        if(inMap(hx,hy)&&isFree(hx,hy)){found=true;break;}
    }
    LOOP for(uint i=0;i<count;i+=stepOnce){
        int x=int(WORK_AT(361+(i)).x&15),y=int((WORK_AT(361+(i)).x>>4)&15),dir=int(WORK_AT(361+(i)).x>>8);
        int gx=hx,gy=hy;
        if(bridgeX>=0){int d=bridgeX<x?0:2;gx=snapped(bridgeX+(d==0?1:0),0,2,d);gy=bridgeY;}
        roadPath(snapped(x,0,2,dir),snapped(y,1,3,dir),gx,gy);
    }
}

// Each pass consumes a full 64-cell permutation even when its search succeeds early.
// 0 = waypoint, 1 = shrines, 2 = roadside test, 3 = unconstrained placement.
void finishOutdoor(bool observedSite){
 // Dark Wood's roads only advance the waypoint roll. In 4 and 6 the
 // following stones/tower still depend on that same stream.
 bool forest=area==4||area==6||(area==5&&!observedSite);
 if(forest)roads();
 if(forest||area==39){
  uint def=area==39?50:area==6?163:160;
  LOOP for(uint passId=forest?0:3;passId<=(area==5?0:3);passId+=stepOnce){
   if(passId==1)advanceRng();
   if(passId==2&&area!=4)continue;
   shuffleRooms(64);
   bool found=false;
   uint placed=0;
   LOOP for(uint i=0;i<64;i+=stepOnce){
    int c=int(WORK_AT(121+i).x),x=1+(c&7),y=1+(c>>3);
    if(passId<2){
     if(isFree(x,y)){
      if(!passId)markWaypoint(int2(x,y)*40+19);
      WORK_AT(10*y+x).x|=passId==0?0x800:0x1000;
      if(++placed==(passId?5:1))break;
     }
     continue;
    }
    bool road=passId==2;
    if(road&&!(readCell(x,y)&128))continue;
    LOOP for(uint k=0;k<(road?8:1);k+=stepOnce){
     int ax=x,ay=y;
     if(road){ax+=int(aroundX(k));ay+=int(aroundY(k));}
     if(fitsAt(ax,ay,def,0)){
      placeExit(ax,ay,def);
      found=true;
      break;
     }
    }
    if(found)break;
   }
   if(found)break;
  }
 }
 LOOP for(int i=0;i<W*H;i+=int(stepOnce)){
  uint c=WORK_AT(0+(i)).x,d=tileDef(c),f=tileFile(c);
  int2 offset=int2(i%W,i/W)*40;
  if(d==51||d==52||d==24||d==25){
   int2 p=d==24?int2(33,26):d==25?int2(26,14):d==52?(f==0?int2(14,21):int2(26,19)):(f==0?int2(14,21):int2(16,19));
   mark(area<=4?area+6:area+5,offset+p);
  }
  if(d==163&&area==6)mark(20,offset+int2(11,15));
  if(d==160&&area==4)mark(140,offset+int2(15,15));
  if(d==50&&area==39)mark(145,offset+int2(41,41));
 }
}
