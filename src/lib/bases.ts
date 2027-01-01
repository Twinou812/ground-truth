/** Military bases and ranges in EPA's release data (Toxics Release Inventory), by their number there. EPA has one point for each,
 * mostly a building on the main post, and one report for all of its land. Fort Bliss has over a million acres of ranges, nearly all
 * outside the post in El Paso. So a report doesn't say that the releases were that many miles away. Factories the military owns,
 * laboratories and the Border Patrol's small ranges aren't here: their point is where they are. */
export const BASES = new Set([
  // Alaska
  "99506SDDSF11530", "99702LSNRF2258C", "99703SDPRT1060G", "99737SRMYFRICHA", "99737SRMYFRICHB",
  // Alabama
  "35898SDDSRBUILD", "36201SDDSR7FRAN", "3620WFRTMCPBX52", "36362SVNCFNOVOS",
  // Arizona
  "85008SRMYN5636E", "85232SRMYN11NFL", "85309SRFRC56CES", "85365SRMYYATTNS", "85369MRNCRAVE3E", "85613SRMYGATTNA", "85707SDDSFINTER", "86015SRMYN1HUGH",
  // Arkansas
  "71602SRMYP10020", "72099SRFRC314CE", "72199SRMYC131MI", "72905SRMYF4THAV",
  // California. EPA's file has San Clemente Island in Compton and Barstow's two in town: pipeline-us/places/facility_points.csv puts them right.
  "90740SNVYN8SEAL", "9190WLPSTTLAPST", "92055MRNCRPOBOX", "92106SNVYN140SY", "9211WNBCSLBLDG9", "92135SNVYN55NMS", "92135SNVYNSTAFF", "92136SDDSN3455S",
  "92145SMRNC45249", "92155NVLMP3420G", "9224WSNVLR165TH", "92257SMRNCNAVYS", "92278SMRNCBLDG1", "92310SDDNTDIREC", "92311SDDSMB505B", "9231WMRNCRENVIR",
  "9251WMRCHR452MS", "93042SNVYN311MA", "93042SNVYN6MILE", "93246SNVYN7AVEN", "93405SRMYC1SNMA", "93437SDDSF747NE", "93451SRMYCHWY11", "93524RFRCF1SROS",
  "93555SNVYN1ADMI", "93727SRFRC5323E", "93928SNVYFAFRCF", "94535SDDSR420AI", "94568SRMYP5THST", "95903SDDSFENDOF", "96113SRRRMSIERR",
  // Massachusetts: Westover, Fort Devens (its ranges and its Superfund site), Camp Edwards, Coast Guard Base Cape Cod, Otis, Hanscom, the old South Weymouth Naval Air Station
  "01022SRFRC250PA", "01434SRMYG4217A", "02542SRMYNBLDG4", "02542SCSTG3162H", "MA7210025154", "MA2570024487", "MA8570024424", "MA2170022022",
  // South Carolina: Shaw, Fort Jackson, Joint Base Charleston, Marine Corps Air Station Beaufort, Parris Island (its ranges and its Superfund site)
  "29152SDDSF517LA", "29207SRMYSESSAY", "29404SRFRC437CE", "29904SDDMCHWY21", "29905SMCMRBLVDD", "SC6170022762",
  // Wisconsin: Fort McCoy
  "54656FRCFMBLDG2",
  // Tennessee: the National Guard's ranges at Smyrna, Arnold Air Force Base, the Holston Army Ammunition Plant, and the old Memphis Defense Depot and Milan Army Ammunition Plant
  "37167SRMYNFITZH", "37389RNLDN100KI", "37660HLSTNWESTS", "TN4210020570", "TN0210020582",
  // Missouri: Fort Leonard Wood and its ranges, Whiteman Air Force Base, Camp Crowder
  "65473STCNGATZTD", "6547WFRTLN169CE", "6530WSDDSF59CES", "64850CMPCR89RAY",
  // Maryland: Indian Head, Patuxent River (its releases and its Superfund site), the ranges at Fort Meade and its Superfund site, Joint Base Andrews (both), Aberdeen Proving Ground (its releases and its two Superfund entries), Naval Support Activity Annapolis, and the Superfund site at Fort Detrick
  "20640SDDND101ST", "MD7170024684", "20670SDDNVNAVAL", "MD7170024536", "20755SDPTF9800S", "2075WFRTGR24685", "2075WFRTMD2699M", "2075WSSSRN449LL", "MD9210020567", "2076WJNTBS3466N", "MD0570024000", "21005BRDNPSTEAP", "MD2210020036", "MD3210021355", "21402SDDNS58BEN", "MDD985397249",
  // Kansas: Fort Riley (its releases and its Superfund site)
  "66442SDDSRAFZNE", "KS6214020756",
  // Washington State: Joint Base Lewis-McChord (its releases and its Superfund entries), Fairchild (both), Naval Air Station Whidbey Island (both), Bangor (both), Yakima Training Center. The shipyard in Bremerton and Naval Station Everett are where their points are.
  "98433SDDSR11MIL", "WA9214053465", "WA7210090067", "WA8570024200", "99011FRCHL100WE", "WA9571924647", "98278SNVYN11LEX", "WA5170090059", "WA6170090058", "98315NVLSBC8521", "WA5170027291", "WA7170027265", "9890WYKMTR97FIR",
  // Utah: Dugway, Hill Air Force Base (its releases, its test range and its Superfund site), Camp Williams, the Tooele Army Depot (both parts and its Superfund site)
  "84022SRMYDSTEDP", "84029SRFRC18MIL", "84056SRFRC7274W", "84065SRMYC178SR", "84074SRMYXDESER", "84074TLRMYSDSTE", "UT0571724350", "UT3213820894",
  // Iowa: Camp Dodge
  "50131SRMYW715NW",
  // North Dakota: Minot Air Force Base
  "58705SRFRC32PEA",
  // Minnesota: Camp Ripley's ranges, the old Twin Cities Army Ammunition Plant, and the Air Force Reserve base's landfill
  "56345SRMYC15HWY", "MN7213820908", "MN8570024275",
  // Delaware: the Army National Guard's River Road range, and Dover Air Force Base with its Superfund site
  "1972WRVRRD1197R", "19902DVRRF436SP", "DE8570024010",
  // New Hampshire: the Army National Guard's Strafford range and the Superfund site at the old Pease Air Force Base
  "0388WSRMYN19AUS", "NH7570024847",
  // Vermont: the Army National Guard's Ethan Allen range
  "05465SRMYTETHAN",
  // Florida: Camp Blanding, Naval Air Station Jacksonville (its releases and its Superfund site), Blount Island, Mayport, Tyndall (both), Naval Air Station Pensacola (both), Eglin, Hurlburt Field, Whiting Field (both), the Pinecastle range, Cape Canaveral, Key West, MacDill, the Avon Park range, and the Superfund sites at Homestead and the old Cecil Field
  "3209WCMPBL5629S", "32212SDDSN6500R", "32226SMCBL5880C", "32228NVLSTOLDMA", "32403SDDTYUSHWY", "32508NSPNS190RA", "32542GLNRF501DE", "32544SRFRC16CES", "3257WSNVYN7183L",
  "32702SNVYP1851N", "32920SDDCPHWYA1", "3304WSDDNSHIGHW", "33621SRFRC7621H", "33825SRFRC29SBL", "FL6170024412", "FL7570024037", "FL1570024124", "FL5170022474", "FL9170024567", "FL2170023244",
  // Maine: the Bangor Air National Guard base, the National Guard's range at Bangor, and the Superfund sites at the old Brunswick Naval Air Station and Loring Air Force Base. The shipyard in Kittery is where its point is.
  "04401MNRNT103MA", "04401SRMYM3HILD", "ME8170022018", "ME9570024522",
  // Georgia: Fort Gordon, Robins, Fort Stewart, the Marine Corps range at Townsend, Kings Bay, the ranges at Moody, the Marine Corps base at Albany, Fort Benning, and the Superfund sites at Albany and Robins
  "30905HQSRMENVNA", "31098SDDSF216OC", "31314SRMYF1550C", "31331SMRNCHWY57", "31547SNVYK1063U", "31699SRFRC3485G", "31704SDDMR814RA", "31905SRMYFUSAIC", "GA7170023694", "GA1570024330",
  // Colorado: Buckley Space Force Base, the Air Force Academy, Fort Carson, and the old Rocky Mountain Arsenal
  "80011SRFRC18401", "80840SRFRC8034E", "80913FRTCRCOMMA", "CO5210020769",
  // Rhode Island: Naval Station Newport (its release report and its Superfund site), the Air National Guard at Quonset, and the old Davisville Navy construction base
  "02841SNVYN1SIMO", "0285WRRNTN2HERC", "RI6170085470", "RI6170022036",
  // Connecticut: Naval Submarine Base New London
  "06349NVLSBCRYST",
  // Idaho: Mountain Home Air Force Base (its release reports and its Superfund site), Orchard Combat Training Center
  "83648SRFRC11LIB",
  "ID3572124557",
  "8370WRCHRD4715S",
  // New Jersey: Naval Weapons Station Earle, Picatinny Arsenal, Joint Base McGuire-Dix-Lakehurst (their release reports and their Superfund sites)
  "07722NVLWP201HW", "0780WSRMYPSTATE", "08640SRMYH5417A", "08733NVLRNRTE54",
  "NJ0170022172", "NJ3210020704", "NJ0570024018", "NJ7170023744",
  // Montana: the National Guard's ranges at Fort Harrison and Limestone Hills
  "5963WFTHRRNGMTE", "5964WLMSTNLDWMA",
  // Ohio: the ranges at Camp Perry, Camp James A. Garfield and Camp Sherman, Wright-Patterson (two records) and the Air National Guard at Rickenbacker
  "4345WSRMYN1LAWR", "4444WHRNGC1438S", "4560WSRMYN2154N", "45433SDDSFDEPAR", "OH7571724312", "4321WHNGRR737MI",
  // Illinois: the ranges at Marseilles, the Air National Guard at Peoria and Springfield, Scott Air Force Base, and the old Joliet (two records) and Savanna Army plants
  "6134WMRSLL17ARM", "61607SRFRC2416S", "62222SCTTR701HA", "62707SRFRC3101J", "IL7213820460", "IL0210090049", "IL3210020803",
  // Louisiana
  "7046WLSNRM34845", "70143SNVYNBELLE", "7105WSRMYN1LUIS", "71110SRFRC2CES3", "7136WLSNRMBLDG4", "71459SDDSR7330M", "71459SRMYJ2271L",
  // Nevada: Nellis, Creech, the Air Force's and the Navy's ranges, Hawthorne, and the Tonopah Test Range
  "89049SDSND1TONO", "89049SNDCR1TONO", "89049TNPHTTNPAH", "89191NLLSF4551D", "89191SRFRC99CES", "8901WCRCHREASTH", "8919WCRCHF4349D", "89415HWTHRSEQTR",
  "89415SRMYHSEC30", "89415SRMYHUSRTE", "8940WNVLRSSHEEL", "8940WSNVLR4755P", "89496SNVYNLNETR", "8949WSNVLRLNETR", "8949WSNVLRNRTHU", "8949WSNVLRUSHWY",
  // Mississippi. The Navy's two small ranges (Camp Keller and Stennis) aren't here: their point is where they are.
  "38901SRMYC3152J", "39309SNVYN429AL", "39407SRMYCBUILD", "3950WCRTCG4715H", "3953WSRFRC58LST", "39710SDDCL555SI",
  // New Mexico
  "87117SRFRC2050W", "88002WHTSNSTEWS", "88103SRFRC8MILE", "88118SRFRC3771S", "88330HLLMNHWY70", "88330SRFRCHWY70",
  // New York
  "10567SCMPSRTE62", "10996SMLTR646SW", "13211SRFRC61EML", "13602SRMYFHQ10T", "1430WSDDSF272KI",
  // Oklahoma
  "73145TNKRR8745E", "73503SRMYFDIREC", "7370WSDDSF14CHA", "7442WCMPGRPBX29", "74501MCLSTHWY69",
  // Oregon
  "9714WCMPRL9124R", "97218SRFRC681NE", "9733WCMPDR39432", "97603SRFRC173FW", "9775WCTSBK2899H", "9783WMTLLT78798",
  // South Dakota: Ellsworth
  "57706SDDSR1161T",
  // Pennsylvania: Fort Indiantown Gap, Letterkenny, Tobyhanna
  "17003SRMYFFRTIN", "17201SDDSRATTNS", "18466TBYHNMAILS",
  // North Carolina: Fort Bragg, Camp Butner, Cherry Point and its bombing range, Seymour Johnson
  "27531SRFRC4CESC", "27581SRMYN539RB", "28307DPTFRDIREC", "28516SMRNCPINEY", "28533SDDSMNCHWY",
  // Wyoming: Camp Guernsey
  "82214SRMYCFREMN",
  // Texas
  "75473SRMYCSH271", "75507SDDRDSDSRR", "7606WSRMYFRT4BX", "76127SNVYN151CH", "76311SDDSH419GA", "76548SRMYFBLDG4", "76801SRMYC561FM", "7690WGDFLL46EAS",
  "7801WCMPST258RA", "78150SDDRN16515", "78236SRFRC1555A", "78236SRFRC1555G", "78257SRMYC4782W", "78363SNVYK554MC", "78419NVLRS11001", "78602SRMYC2SH95",
  "78843LGHLN561LI", "79607SRFRC713RD", "79916SRMYRTAYLO",
  // Kentucky
  "40121SRMYRBLDG7", "40475SRMYB2091K", "42223SDDSR8MILE", "42223SRMYF8MILE", "42345SRMYN4675S",
  // West Virginia
  "26537SRMYC24ARM",
]);
