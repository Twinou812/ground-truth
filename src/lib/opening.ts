/** The one setting for the opening screen (src/components/Opening.tsx): "first" shows it until a person presses OK on this
 * device, "every" each time the site is opened or loaded again. Building with NEXT_PUBLIC_OPENING=every tries the other way. */
export const OPENING: "every" | "first" = process.env.NEXT_PUBLIC_OPENING === "every" ? "every" : "first";

/** With "first", the OK is kept under this name on the person's device. It is never sent anywhere. */
export const OPENING_KEY = "gt-opening-ok";

/** Kept only until the tab closes: the person went from the opening screen to read the About page. With no signal that
 * loads the page anew, and it has to open there without asking again. */
export const READING_KEY = "gt-opening-reading";

/** Runs in the page head, before anything is drawn, so the page behind never flashes. The styles in globals.css show the
 * opening screen, and hide all else, while <html> has data-opening. With no JavaScript the pages stay readable. */
export const OPENING_SCRIPT = `(function(){try{if(${
  OPENING === "first" ? `localStorage.getItem("${OPENING_KEY}")==="1"||` : ""
}location.pathname.indexOf("/about")===0&&sessionStorage.getItem("${READING_KEY}")==="1")return}catch(e){}document.documentElement.dataset.opening="1"})()`;
