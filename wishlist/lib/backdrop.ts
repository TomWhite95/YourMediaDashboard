import type {MouseEvent} from "react";
// Selecting text in a window and letting go outside it also ends in a "click" on the backdrop.
// Close only when the press started there too.
export const backdrop=(close:()=>void)=>({
 onMouseDown:(e:MouseEvent<HTMLElement>)=>{e.currentTarget.dataset.pressed=e.target===e.currentTarget?"1":""},
 onClick:(e:MouseEvent<HTMLElement>)=>{if(e.target===e.currentTarget&&e.currentTarget.dataset.pressed)close()}
});
