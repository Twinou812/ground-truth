/** Water systems that mostly sell their water to other systems and serve few homes straight from their own pipes, by EPA's number. EPA's
 * record marks each as a wholesaler, and its service map gives it all the land that its water goes to. So a report said that Humboldt Bay's
 * water district, with 680 people of its own in EPA's count, "covers about 100%" of Eureka, and named it before the city's own system. Read in
 * EPA's records on December 28, 2026. One with nobody of its own needs no row: sellsOn goes by EPA's count of 0. */
export const WHOLESALERS = new Set([
  // Arkansas: Benton-Washington Regional Public Water Authority
  "AR0000871",
  // California: Zone 7 Water Agency (Pleasanton, Livermore, Dublin), Humboldt Bay Municipal Water District (Eureka, Arcata, McKinleyville)
  "CA0110010", "CA1210013",
  // Kentucky: the regional commissions of Greater Fleming County, Cave Run and Logan and Todd counties
  "KY0351008", "KY0831010", "KY1101005",
  // Texas: Houston County WCID 1, San Patricio Municipal Water District
  "TX1130010", "TX2050011",
]);

/** True for a system that brings water to few homes itself, or to none: it stands after the ones that do. */
export const sellsOn = (s: { pwsid: string; population: number }) => s.population === 0 || WHOLESALERS.has(s.pwsid);
