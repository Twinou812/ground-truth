/** Military bases and ranges in EPA's release data (Toxics Release Inventory), by their number there. EPA has one point for each,
 * mostly a building on the main post, and one report for all of its land. Fort Bliss has over a million acres of ranges, nearly all
 * outside the post in El Paso. So a report doesn't say that the releases were that many miles away. Factories the military owns,
 * laboratories and the Border Patrol's small ranges aren't here: their point is where they are. */
export const BASES = new Set([
  // Alaska
  "99506SDDSF11530", "99702LSNRF2258C", "99703SDPRT1060G", "99737SRMYFRICHA", "99737SRMYFRICHB",
  // Arizona
  "85008SRMYN5636E", "85232SRMYN11NFL", "85309SRFRC56CES", "85365SRMYYATTNS", "85369MRNCRAVE3E", "85613SRMYGATTNA", "85707SDDSFINTER", "86015SRMYN1HUGH",
  // Louisiana
  "7046WLSNRM34845", "70143SNVYNBELLE", "7105WSRMYN1LUIS", "71110SRFRC2CES3", "7136WLSNRMBLDG4", "71459SDDSR7330M", "71459SRMYJ2271L",
  // New Mexico
  "87117SRFRC2050W", "88002WHTSNSTEWS", "88103SRFRC8MILE", "88118SRFRC3771S", "88330HLLMNHWY70", "88330SRFRCHWY70",
  // Oklahoma
  "73145TNKRR8745E", "73503SRMYFDIREC", "7370WSDDSF14CHA", "7442WCMPGRPBX29", "74501MCLSTHWY69",
  // Texas
  "75473SRMYCSH271", "75507SDDRDSDSRR", "7606WSRMYFRT4BX", "76127SNVYN151CH", "76311SDDSH419GA", "76548SRMYFBLDG4", "76801SRMYC561FM", "7690WGDFLL46EAS",
  "7801WCMPST258RA", "78150SDDRN16515", "78236SRFRC1555A", "78236SRFRC1555G", "78257SRMYC4782W", "78363SNVYK554MC", "78419NVLRS11001", "78602SRMYC2SH95",
  "78843LGHLN561LI", "79607SRFRC713RD", "79916SRMYRTAYLO",
]);
