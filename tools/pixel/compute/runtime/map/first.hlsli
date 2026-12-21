uint keyA(uint i){return ((fetch(0u+i/5u)>>(6u*(i%5u)))&63u);}
uint keyB(uint i){return ((fetch(205u+i/4u)>>(7u*(i%4u)))&127u);}
uint rectIndex(uint i){return ((fetch(209u+i/4u)>>(8u*(i%4u)))&255u);}
uint rectData(uint i){return fetch(299u+i);}
uint fixedXY(uint i){return fetch(597u+((fetch(629u+i/6u)>>(5u*(i%6u)))&31u));}
uint fixedDim(uint i){return fetch(636u+((fetch(649u+i/8u)>>(4u*(i%8u)))&15u));}
uint mazeInfo(uint i){return fetch(654u+((fetch(667u+i/8u)>>(4u*(i%8u)))&15u));}
uint warpXY(uint i){return fetch(672u+((fetch(710u+i/5u)>>(6u*(i%5u)))&63u));}
void initMaps(){
lookup[0]=uint4(0x40c2040u,0x81c6085u,0xa047189u,0xd08130bu);
lookup[1]=uint4(0x71823ceu,0x11c6450u,0x20544d2u,0x6085115u);
lookup[2]=uint4(0x16189216u,0x13185c1u,0x23ce342u,0x6450586u);
lookup[3]=uint4(0x699056u,0x510309bu,0x1e756702u,0x185db59cu);
lookup[4]=uint4(0xe8026dfu,0x2159c08fu,0x196d6722u,0x309b01au);
lookup[5]=uint4(0x23182144u,0x1b8c679du,0x26df964u,0x608f3a0u);
lookup[6]=uint4(0x23191423u,0x152799bu,0x2144542u,0x6248586u);
lookup[7]=uint4(0xc617056u,0xf38d081u,0x11416182u,0x1a641586u);
lookup[8]=uint4(0x40c26c0u,0x8586085u,0x176d6189u,0x2009b7d8u);
lookup[9]=uint4(0x161823ceu,0x1b586450u,0x26c0699u,0x1c085103u);
lookup[10]=uint4(0x1671e756u,0x1b7d85dbu,0x23ce802u,0x1c8a159cu);
lookup[11]=uint4(0x6996d6u,0x510309bu,0x9223182u,0x2591b8c6u);
lookup[12]=uint4(0xe8026dfu,0x108c608fu,0x266e3191u,0x3081027u);
lookup[13]=uint4(0x29a02144u,0x1a68248u,0x204c2cau,0x280aba8du);
lookup[14]=uint4(0x29a11b29u,0x152d481u,0x2144542u,0x28248ba8u);
lookup[15]=uint4(0xc61706eu,0x2ba8d081u,0x11b2ea02u,0x2f641ba8u);
lookup[16]=uint4(0x40c26c0u,0x1dbb0085u,0x176eec1eu,0x2009b7d8u);
lookup[17]=uint4(0x2ec02aeau,0x1bbb08b1u,0x26c0bd9u,0x28085103u);
lookup[18]=uint4(0x32a1e772u,0x1b7e591bu,0x2aea802u,0x2846cca8u);
lookup[19]=uint4(0x14ce66f2u,0x5115081u,0x922ea02u,0x185c1ba8u);
lookup[20]=uint4(0x2a34204cu,0x2cba80abu,0x1906ea11u,0x309b02fu);
lookup[21]=uint4(0x2ea02144u,0x1bba8248u,0x26df617u,0x280abaa0u);
lookup[22]=uint4(0x2ea11b2eu,0x1b02f65bu,0x21440c2u,0x3079dbb0u);
lookup[23]=uint4(0x1f6176eeu,0x2baa009bu,0x22c6ec02u,0x2f65bbb0u);
lookup[24]=uint4(0x40c26c0u,0x8ca8085u,0x246f2a09u,0x2009b7e5u);
lookup[25]=uint4(0x32a02aeau,0x1bca846cu,0x2d00ce6u,0x28085103u);
lookup[26]=uint4(0x7a09207u,0x34d4b2b4u,0x2aea342u,0x28d901e8u);
lookup[27]=uint4(0x14b77d07u,0x51150b4u,0x9216a02u,0x185f45a8u);
lookup[28]=uint4(0x2a342d35u,0x105a80abu,0x38d16a36u,0x30b902fu);
lookup[29]=uint4(0x16c02144u,0x395b079du,0x2e7a617u,0x300abaa0u);
lookup[30]=uint4(0x16c3b856u,0x3902fe39u,0x21440c2u,0x2879d8e8u);
lookup[31]=uint4(0x3a964e63u,0x2baa00b9u,0x36423a02u,0x33f398e8u);
lookup[32]=uint4(0x4542d14u,0x85a8085u,0x17d16a09u,0xd0b4d58u);
lookup[33]=uint4(0x16a02aeau,0x345a8d90u,0x2e40bf8u,0x28085103u);
lookup[34]=uint4(0x16a09216u,0x39e985f9u,0x2aea802u,0x28d905a8u);
lookup[35]=uint4(0xbf8e56u,0x51030b9u,0x1e756c02u,0x185f95b0u);
lookup[36]=uint4(0x2a802e7au,0x215b00abu,0x38e56c3bu,0x30b902fu);
lookup[37]=uint4(0x23a02144u,0x398e8248u,0x2e7a964u,0x280abaa0u);
lookup[38]=uint4(0x23a36423u,0x1033f39u,0x3d1440fdu,0x282481e8u);
lookup[39]=uint4(0x352ca047u,0xfabef41u,0x36407a3du,0x134811e8u);
lookup[40]=uint4(0x457d054u,0x85a8f45u,0x17056a09u,0x3ef41d58u);
lookup[41]=uint4(0x16a3d3eau,0x15a8d90u,0x3d6c0699u,0x30f45103u);
lookup[42]=uint4(0x16c1e756u,0x1be985dbu,0x3d3eaffdu,0x30ee15b0u);
lookup[43]=uint4(0x6996d6u,0x5103f5bu,0x1e763a3du,0x2591b8e8u);
lookup[44]=uint4(0x2affd6fau,0x108e8f4fu,0x266e3a36u,0x15f41527u);
lookup[45]=uint4(0x16a3d144u,0x15a8248u,0x3d075617u,0x28f4fabeu);
lookup[46]=uint4(0x16a36416u,0x1b01a641u,0x3d1440fdu,0x282485a8u);
lookup[47]=uint4(0x3a6176d6u,0xfabff5bu,0x36416a3du,0x1a65b5a8u);
lookup[48]=uint4(0x40fd6c0u,0x1d5b0f45u,0x176d6c1eu,0x3ff5be98u);
lookup[49]=uint4(0x16c3d3eau,0x1b5b0ee1u,0x3d6c0699u,0x28f45103u);
lookup[50]=uint4(0x23a09223u,0x1bea591bu,0x3d3eaffdu,0x28d908e8u);
lookup[51]=uint4(0x9e66e3u,0x850a0c0u,0x8b16243u,0x8b160c6u);
lookup[52]=uint4(0x8f1e0c6u,0x3020100u,0x7060504u,0xb0a0908u);
lookup[53]=uint4(0xf0e0d0cu,0x13121110u,0x3161514u,0x1a191817u);
lookup[54]=uint4(0x1d1c1b08u,0x201f121eu,0x23032221u,0x8262524u);
lookup[55]=uint4(0x2a292827u,0x2d2c2b0du,0x302f0d2eu,0x1f123231u);
lookup[56]=uint4(0x3353433u,0x38373604u,0x3a391312u,0x3c23033bu);
lookup[57]=uint4(0x27083e3du,0x841403fu,0x44434227u,0x46452f0du);
lookup[58]=uint4(0x482f0d47u,0x1f124a49u,0x3024c4bu,0x114e4d04u);
lookup[59]=uint4(0x504f1312u,0x51230322u,0x2f0d2e52u,0x12325453u);
lookup[60]=uint4(0x4756551fu,0x58572f0du,0x591f124au,0x908075au);
lookup[61]=uint4(0x121e5c5bu,0x265e5d1fu,0x605f2708u,0x612b0d2au);
lookup[62]=uint4(0x4033562u,0x12386463u,0x41666513u,0x68672708u);
lookup[63]=uint4(0x692f0d44u,0x2303226au,0xd2e6c6bu,0x326e6d2fu);
lookup[64]=uint4(0x706f1f12u,0x712f0d47u,0x1f124a72u,0x12731d1cu);
lookup[65]=uint4(0x75212074u,0x3a390403u,0x3c170376u,0x1b08773du);
lookup[66]=uint4(0x878403fu,0x79494809u,0x504f1312u,0x57040375u);
lookup[67]=uint4(0x13127958u,0x12735c5bu,0x78666574u,0x6a690908u);
lookup[68]=uint4(0x71040375u,0x13127972u,0x87a0605u,0x7b34331bu);
lookup[69]=uint4(0x43421703u,0x452b0d7cu,0xe0d7d46u,0xd7d5655u);
lookup[70]=uint4(0x7a5a590eu,0x62611b08u,0x6717037bu,0x2b0d7c68u);
lookup[71]=uint4(0xd7d706fu,0x7e0b0a0eu,0x37362b0du,0x6374127fu);
lookup[72]=uint4(0x74127f64u,0x83828180u,0x87868584u,0x89888483u);
lookup[73]=uint4(0x8b84838au,0x8483828cu,0x83878e8du,0x8a908f84u);
lookup[74]=uint4(0x92918483u,0x93848382u,0x84838a94u,0x18881400u);
lookup[75]=uint4(0x4032118u,0x16a81400u,0x8378118u,0x15181338u);
lookup[76]=uint4(0xc264190u,0x13881388u,0x10164190u,0x14c81270u);
lookup[77]=uint4(0x4403c0c8u,0x15b81090u,0x4032118u,0x14c811a8u);
lookup[78]=uint4(0x8678118u,0x133811f8u,0xc564190u,0x13881388u);
lookup[79]=uint4(0x10464190u,0x12e81130u,0x4403c0c8u,0x11d010e0u);
lookup[80]=uint4(0x4032118u,0x11a811f8u,0x89461e0u,0x11f813d8u);
lookup[81]=uint4(0xc864190u,0x13881388u,0x10764190u,0x110814f0u);
lookup[82]=uint4(0x4403c0c8u,0x174815e0u,0x4032118u,0x156815e0u);
lookup[83]=uint4(0x8378118u,0x13d81518u,0xcb64190u,0x13881388u);
lookup[84]=uint4(0x10a64190u,0x12e81630u,0x4403c0c8u,0x16081040u);
lookup[85]=uint4(0x4032118u,0x15e01158u,0x8d461e0u,0x15181338u);
lookup[86]=uint4(0xcc64190u,0x160814c8u,0x4403c0c8u,0x14280f00u);
lookup[87]=uint4(0x4032118u,0x14001018u,0x8d461e0u,0x133811f8u);
lookup[88]=uint4(0xce64190u,0x12481310u,0x4403c0c8u,0x122014c8u);
lookup[89]=uint4(0x4032118u,0x11f815e0u,0x9078118u,0x13d81518u);
lookup[90]=uint4(0xcf64190u,0x156814c8u,0x4403c0c8u,0x16f81590u);
lookup[91]=uint4(0x4032118u,0x15e014c8u,0x92461e0u,0x15181338u);
lookup[92]=uint4(0xd164190u,0x16a812e8u,0x4403c0c8u,0x11801090u);
lookup[93]=uint4(0x4032118u,0x115811a8u,0x9478118u,0x133811f8u);
lookup[94]=uint4(0xd364190u,0x14c811a8u,0x4403c0c8u,0x10401270u);
lookup[95]=uint4(0x4032118u,0x10181388u,0x9478118u,0x11f813d8u);
lookup[96]=uint4(0xd564190u,0x12e81568u,0x4403c0c8u,0x12c01630u);
lookup[97]=uint4(0x4032118u,0x11a81568u,0x97461e0u,0x11f813d8u);
lookup[98]=uint4(0xd664190u,0x11a81310u,0x4403c0c8u,0x14a01770u);
lookup[99]=uint4(0x4032118u,0x138816a8u,0x97461e0u,0x13d81518u);
lookup[100]=uint4(0xd864190u,0x179811d0u,0x4032118u,0x16a812e8u);
lookup[101]=uint4(0x8678118u,0x15181338u,0xd964190u,0x165813b0u);
lookup[102]=uint4(0x4032118u,0x156814c8u,0x8678118u,0x13d81518u);
lookup[103]=uint4(0xda64190u,0x14f01040u,0x4032118u,0x14c81158u);
lookup[104]=uint4(0x89461e0u,0x15181338u,0xdb64190u,0x13100f00u);
lookup[105]=uint4(0x4032118u,0x12e81018u,0x89461e0u,0x133811f8u);
lookup[106]=uint4(0xdc64190u,0x118011a8u,0x4032118u,0x115812c0u);
lookup[107]=uint4(0x9078118u,0x133811f8u,0xdd64190u,0x10401388u);
lookup[108]=uint4(0x4032118u,0x101814a0u,0x9078118u,0x11f813d8u);
lookup[109]=uint4(0xde64190u,0x13d81630u,0x4032118u,0x12c01568u);
lookup[110]=uint4(0x92461e0u,0x11f813d8u,0xdf64190u,0x15b81770u);
lookup[111]=uint4(0x4032118u,0x14a016a8u,0x92461e0u,0x13d81518u);
lookup[112]=uint4(0xe064190u,0x179812e8u,0x4032118u,0x16a81400u);
lookup[113]=uint4(0xa178118u,0x165814c8u,0x4032118u,0x156815e0u);
lookup[114]=uint4(0xa178118u,0x15181590u,0x4032118u,0x15e014c8u);
lookup[115]=uint4(0xa2461e0u,0x10e01630u,0x4032118u,0x11a81568u);
lookup[116]=uint4(0xa3461e0u,0x12c01770u,0x4032118u,0x138816a8u);
lookup[117]=uint4(0xa3461e0u,0x11f81630u,0x4032118u,0x12c01568u);
lookup[118]=uint4(0xa2461e0u,0x13d81770u,0x4032118u,0x14a016a8u);
lookup[119]=uint4(0xa2461e0u,0x15b812c0u,0x4032118u,0x14c811a8u);
lookup[120]=uint4(0xa478118u,0x113015e0u,0x4032118u,0x11f815e0u);
lookup[121]=uint4(0xa578118u,0x118012c0u,0x4032118u,0x115811a8u);
lookup[122]=uint4(0xa678118u,0x104014a0u,0x4032118u,0x10181388u);
lookup[123]=uint4(0xa678118u,0x17981400u,0x4032118u,0x16a812e8u);
lookup[124]=uint4(0xa478118u,0x165815e0u,0x4032118u,0x156814c8u);
lookup[125]=uint4(0xa478118u,0x109012c0u,0x4032118u,0x115812c0u);
lookup[126]=uint4(0xa578118u,0xf5014a0u,0x4032118u,0x101814a0u);
lookup[127]=uint4(0xa578118u,0x160816a8u,0x4032118u,0x15e014c8u);
lookup[128]=uint4(0xa7461e0u,0x11d01748u,0x4032118u,0x11a81568u);
lookup[129]=uint4(0xa8461e0u,0x13b01888u,0x4032118u,0x138816a8u);
lookup[130]=uint4(0xa8461e0u,0x12e81748u,0x4032118u,0x12c01568u);
lookup[131]=uint4(0xa7461e0u,0x14c81888u,0x4032118u,0x14a016a8u);
lookup[132]=uint4(0xa7461e0u,0x13d81518u,0xe964190u,0x14c816a8u);
lookup[133]=uint4(0x4403c0c8u,0x15181338u,0xea64190u,0x15181338u);
lookup[134]=uint4(0xeb64190u,0x133811f8u,0xec64190u,0x133811f8u);
lookup[135]=uint4(0xed64190u,0x13d81518u,0xee64190u,0x133811f8u);
lookup[136]=uint4(0xef64190u,0x15181338u,0xf064190u,0x11f813d8u);
lookup[137]=uint4(0xf164190u,0x11f813d8u,0xf264190u,0x11f813d8u);
lookup[138]=uint4(0xf364190u,0x13d81518u,0xf464190u,0x170239f8u);
lookup[139]=uint4(0x14764190u,0x15723a48u,0x1b764190u,0x13e23a98u);
lookup[140]=uint4(0x1f664190u,0x13883a98u,0x68016940u,0x166c61a8u);
lookup[141]=uint4(0x9f564190u,0x152238b8u,0x14764190u,0x13923908u);
lookup[142]=uint4(0x1b964190u,0x13e23a98u,0x1f864190u,0x15c23bd8u);
lookup[143]=uint4(0x14764190u,0x14323c28u,0x1bb64190u,0x13e23a98u);
lookup[144]=uint4(0x1fa64190u,0x152238b8u,0x14a64190u,0x15723a48u);
lookup[145]=uint4(0x1bc64190u,0x13423778u,0x14a64190u,0x13923908u);
lookup[146]=uint4(0x1bd64190u,0x12a23c78u,0x14164190u,0x14323c28u);
lookup[147]=uint4(0x1bc64190u,0x15c23bd8u,0x14464190u,0x15723a48u);
lookup[148]=uint4(0x1be64190u,0x14823db8u,0x14464190u,0x14323c28u);
lookup[149]=uint4(0x1bd64190u,0x0u,0x13881d4cu,0x19641d4cu);
lookup[150]=uint4(0x1f401d4cu,0x251c1d4cu,0x2af81d4cu,0x30d41d4cu);
lookup[151]=uint4(0x33401d4cu,0x35ac1d4cu,0x38181d4cu,0x13882710u);
lookup[152]=uint4(0x19642710u,0x1f402710u,0x138830d4u,0x196430d4u);
lookup[153]=uint4(0x1f4030d4u,0x251c30d4u,0x2af830d4u,0x13883a98u);
lookup[154]=uint4(0x12c03a98u,0xf3c3714u,0x1388445cu,0x1964445cu);
lookup[155]=uint4(0x1f40445cu,0x13884e20u,0x12de4e0cu,0x138857e4u);
lookup[156]=uint4(0x196457e4u,0x1f4057e4u,0x251c57e4u,0x138861a8u);
lookup[157]=uint4(0x166c61a8u,0x0u,0x8310400u,0x941cc5u);
lookup[158]=uint4(0x1ee6b16au,0x2b49ca30u,0x37ace2f6u,0xffbbcu);
lookup[159]=uint4(0x0u,0x3e803e8u,0x780078u,0x280028u);
lookup[160]=uint4(0x960096u,0x5a0140u,0xc80118u,0x7080866u);
lookup[161]=uint4(0x64005au,0xaa008cu,0x9b006eu,0xf000d7u);
lookup[162]=uint4(0x1900190u,0x0u,0x22211111u,0x11131102u);
lookup[163]=uint4(0x11176541u,0xcba11198u,0x0u,0x787801u);
lookup[164]=uint4(0x787804u,0x787806u,0x282824u,0x282818u);
lookup[165]=uint4(0x282814u,0x282810u,0x28280cu,0x46320au);
lookup[166]=uint4(0x3c3c0cu,0x3c3c0eu,0x3c3c10u,0x0u);
lookup[167]=uint4(0x22321u,0x76504400u,0xcba90008u,0xcba00u);
}
void loadWarps(){
lookup[168]=uint4(0x0u,0x1e11u,0x1425u,0x1411u);
lookup[169]=uint4(0x1e16u,0x3547u,0x6742u,0x3033u);
lookup[170]=uint4(0x2133u,0x212eu,0x5d10u,0x614u);
lookup[171]=uint4(0xb0au,0x150fu,0x1015u,0x1501u);
lookup[172]=uint4(0x1506u,0x261du,0x1213u,0x1718u);
lookup[173]=uint4(0x2118u,0xb1eu,0x1f14u,0x1222u);
lookup[174]=uint4(0x1713u,0x211du,0x2622u,0x1a1eu);
lookup[175]=uint4(0x61eu,0x1f1eu,0x3314u,0x241eu);
lookup[176]=uint4(0x2428u,0x2420u,0x1722u,0x2122u);
lookup[177]=uint4(0x1c18u,0x121du,0x0u,0x0u);
lookup[178]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[179]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[180]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[181]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[182]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[183]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[184]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[185]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[186]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[187]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[188]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[189]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[190]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[191]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[192]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[193]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[194]=uint4(0x41000u,0x2080u,0x40000c3u,0x1040004u);
lookup[195]=uint4(0x82000u,0x30c0u,0x5000104u,0x81c0006u);
lookup[196]=uint4(0x249000u,0xa280u,0x0u,0x0u);
lookup[197]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[198]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[199]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[200]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[201]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[202]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[203]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[204]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[205]=uint4(0x0u,0x2c0u,0xb00000cu,0x340000u);
lookup[206]=uint4(0xe000u,0x3c0u,0x10000010u,0x0u);
lookup[207]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[208]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[209]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[210]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[211]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[212]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[213]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[214]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[215]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[216]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[217]=uint4(0x11000u,0x480u,0x14000013u,0x0u);
lookup[218]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[219]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[220]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[221]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[222]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[223]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[224]=uint4(0x0u,0x0u,0x15000000u,0x540000u);
lookup[225]=uint4(0x15000u,0x580u,0x18000017u,0x640000u);
lookup[226]=uint4(0x1a000u,0x540u,0x1b000015u,0x6c0000u);
lookup[227]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[228]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[229]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[230]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[231]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[232]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[233]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[234]=uint4(0x0u,0x0u,0x0u,0x0u);
lookup[235]=uint4(0x1d55c000u,0x207de795u,0x22000021u,0x24600023u);
lookup[236]=uint4(0x965000u,0x11640u,0x0u,0x0u);
lookup[237]=uint4(0x0u,0x0u,0x0u,0x0u);
}
// Four directed doorway bits, random stream per room and an independent level stream.
static uint2 rng;
static uint nroom;
static int2 lowRoom,highRoom;
int2 cell(uint i){return asint(WORK_AT(i).xy);}
uint maskFor(uint d){return (0x4281u>>(4*d))&15;}
int2 stepDir(uint d){return d==0?int2(-1,0):d==1?int2(0,-1):d==2?int2(1,0):int2(0,1);}
void joinRooms(uint a,uint b,uint d){
 WORK_AT(64+a).x|=maskFor(d);
 WORK_AT(64+b).x|=maskFor((d+2)&3);
}
uint roomRoll(uint j){
 uint2 v=WORK_AT(j).zw;uint t=roll(v);WORK_AT(j).zw=v;return t;
}
// Room growth precedes the shuffle and bridge passes that reuse rows
// 128..191. Index each axis by coordinate and each room by one of 60
// bits. A connected set of <=60 unit steps (plus a neighbour probe)
// cannot alias another coordinate 64 units away.
uint2 columnRooms(int x){return WORK_AT(128+(x&63)).xy;}
uint2 rowRooms(int y){return WORK_AT(128+(y&63)).zw;}
void indexRoom(int2 p,uint id){
 uint bit=1u<<(id&31u);
 uint2 flag=id<32u?uint2(bit,0):uint2(0,bit);
 WORK_AT(128+(p.x&63)).xy|=flag;
 WORK_AT(128+(p.y&63)).zw|=flag;
}
bool occupied(int2 p){
 return any(columnRooms(p.x)&rowRooms(p.y));
}
bool grow(uint from,uint dir,bool merge){
 uint2 next=newRoom(rng);int2 at=cell(from)+stepDir(dir);
 if(occupied(at)||nroom>=60)return false;
 // Only a successful insertion can change the bounds. Reuse at here
 // instead of reading the last room on every failed attempt.
 lowRoom=min(lowRoom,at);highRoom=max(highRoom,at);
 WORK_AT(nroom)=uint4(asuint(at),next);
 WORK_AT(64+nroom)=0;
 joinRooms(from,nroom,dir);
 if(merge){
  uint2 adjacent=((columnRooms(at.x-1)|columnRooms(at.x+1))&rowRooms(at.y))|
                 ((rowRooms(at.y-1)|rowRooms(at.y+1))&columnRooms(at.x));
  // The parent was linked above and must never take a merge draw.
  adjacent[from>>5]&=~(1u<<(from&31u));
  // Keep the original descending room order and each room's RNG stream.
  LOOP while(any(adjacent)){
   uint k=adjacent.y?32u+firstbithigh(adjacent.y):firstbithigh(adjacent.x);
   adjacent[k>>5]^=1u<<(k&31u);
   if(WORK_AT(64+k).y!=0)continue;
   int2 v=cell(k)-at;
   uint draw=roomRoll(k);
   if(draw%1000<(area==92?800:500))joinRooms(nroom,k,v.x<0?0:v.y<0?1:v.x>0?2:3);
  }
 }
 indexRoom(at,nroom);
 nroom++;return true;
}
// The common maze builder runs after the act-specific layout is known.
static uint mazeRequest;
static uint cfgA,cfgB;
static uint savedWest,savedEast;
static uint stationAct;
static int2 stationPos;
void outdoorRect(uint id,out int2 o,out int2 size,out uint shape){
 uint pos=id==1?0:id==2?1:id==3?2:id==4?3:id==17?4:id==5?0:id==6?1:id==7?2:id==26?3:4;
 uint cfg=id<=4||id==17?cfgA:cfgB;
 uint q=rectIndex(cfg*5+pos)*2,r=rectData(q+1);
 o=unpack(rectData(q));size=int2(r&1023,(r>>10)&1023);shape=((r>>20)&63)-1;
}
static int2 moorBridge;
#include "plains_waypoint.hlsli"
void gateTo(uint id,int dist){
 int2 o,b;uint s;outdoorRect(id,o,b,s);
 bool vertical=o.x==orig.x+span.x||orig.x==o.x+b.x;
 if((area==1&&orig.x<o.x)||(area==2&&orig.x>o.x&&id==1))dist=80;
 int2 p=max(o,orig)-orig+(vertical?int2(0,dist):int2((id==1||area==1)?152:dist,0));
 mark(id,p);
 if(area==2&&id==1)moorBridge=p;
 if(area==3&&id==2)plainsWaypoint(p);
 if(area==1)markWaypoint(p.x==0?int2(84,69):p.x==span.x?int2(179,49):p.y==0?int2(114,9):int2(119,94));
}
void locateFirst(){
 uint2 state=uint2(game,666);roll(state);uint k=0;
 LOOP for(uint t=0;t<6;t+=stepOnce)k|=(roll(state)&3)<<(2*t);
 uint first=(k&31)|(((k>>6)&7)<<5)|(((k>>10)&3)<<8);
 cfgA=savedWest?savedWest-1:keyA(first);
 cfgB=savedEast?savedEast-1:keyB(k&15);
 int2 m,b;uint h;outdoorRect(6,m,b,h);
 uint2 cr=levelRng(27);
 court=m.x==14600?2-(k&1):m.x==15400?1-(k&1):roll(cr)%3;
 area=0;
 LOOP for(uint j=0;j<10;j+=stepOnce){
  uint idx=rectIndex((j<5?cfgA:cfgB)*5+j%5)*2,v=rectData(idx+1);
  orig=unpack(rectData(idx));span=int2(v&1023,(v>>10)&1023);
  if(inside(person,orig,span)){area=v>>26;board=((v>>20)&63)-1;break;}
 }
 if(!area){
  LOOP for(uint i=8;i<=38;i+=stepOnce){
   if(i==17||i==26||i==28)continue;
   orig=unpack(fixedXY(i));span=unpack(fixedDim(i));
   if(inside(person,orig,span)){area=i;break;}
  }
  if(!area&&inside(person,unpack(fixedXY(28)),unpack(fixedDim(28))))area=28;
 }
}
// Only real Act I waypoint signals can select a replacement layout.
// Require a single level and origin among layouts with the best agreement.
void recoverFirst(){
 if(area||stationAct!=1||any(abs(person-stationPos)>48))return;
 bool west=stationPos.x<10000;
 uint original=west?cfgA:cfgB;
 int best=-1;bool tied=false;uint selected=0,slot=0;
 LOOP for(uint row=west?0:64;row<(west?64:72);row+=stepOnce){
   int score=0;
   [loop]for(uint k=0;k<5;k+=stepOnce)score+=int(rectIndex(row*5+k)==rectIndex(original*5+k));
   if(score<best)continue;
   LOOP for(uint j=0;j<4;j+=stepOnce){
    uint idx=2*rectIndex(row*5+j),v=rectData(idx+1),id=v>>26;
    if(id!=1&&id!=3&&id!=4&&id!=5&&id!=6)continue;
    int2 b=unpack(rectData(idx)),wh=int2(v&1023,(v>>10)&1023);
    if(!inside(person,b,wh)||!inside(stationPos,b,wh))continue;
    if(score==best){
     if(rectData(slot)!=rectData(idx)||(rectData(slot+1)>>26)!=id)tied=true;
    }else{slot=idx;best=score;selected=row;tied=false;}
   }
 }
 if(best>=0&&!tied){
  if(west)savedWest=selected+1;else savedEast=selected+1;
  locateFirst();
 }
}
void identify(){
 if(!area)return;
 uint maze=mazeInfo(area);
 if(maze){mazeRequest=maze;return;}
 // Physical borders also determine the camp, bridge and Cold Plains
 // waypoint. They must be reconstructed even if a caption is disabled.
 if(area==1)gateTo(2,112);
 if(area==2){gateTo(1,112);gateTo(3,101);}
 if(area==3){gateTo(2,101);gateTo(4,141);gateTo(17,61);}
 if(area==4)gateTo(3,141);
 if(area==5)gateTo(6,141);
 if(area==6){gateTo(5,141);gateTo(7,141);}
 if(area==7)gateTo(6,141);
 if(area==17)gateTo(3,61);
 if(area==25){
  uint2 x=levelRng(25);bool v=(roll(x)&1)!=0;
  mark(24,v?int2(70,126):int2(135,61));mark(142,v?int2(65,15):int2(21,70));
 }
 if(area==27){
  mark(28,court==0?int2(0,140):court==1?int2(141,0):int2(280,140));
  markWaypoint(court==0?int2(159,134):court==1?int2(154,119):int2(129,154));
 }
}
