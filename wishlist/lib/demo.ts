import type {Game,Point} from "./scoring";
function example(title:string,price:number,regular:number,series:number[],shop="Steam"):Game{
 // Synthetic weekly observations, not real prices or current offers.
 const start=new Date("2025-12-26T12:00:00Z").getTime();
 const history:Point[]=Array.from({length:52},(_,i)=>({date:new Date(start+i*7*86400000).toISOString().slice(0,10),price:series[Math.min(series.length-1,Math.floor(i*series.length/52))]}));
 return{id:title.toLowerCase().replace(/[^a-z0-9]+/g,"-"),title,price,regular,shop,history,allTimeLow:Math.min(price,...series),updated:"Demo",available:true};
}
export const demo:Game[]=[
 example("The Last of Us Part II Remastered",19.99,39.99,[39.99,39.99,29.99,39.99,39.99,26.79,39.99,39.99,26.79,39.99,39.99,26.79]),
 example("Returnal",15.99,49.99,[49.99,24.99,49.99,49.99,24.99,49.99,19.99,49.99,49.99,19.99,49.99,49.99],"Fanatical"),
 example("Armored Core VI: Fires of Rubicon",29.99,49.99,[49.99,49.99,34.99,49.99,49.99,34.99,49.99,34.99,49.99,34.99,49.99,49.99]),
 example("Hades II",18.74,24.99,[24.99,24.99,24.99,24.99,24.99,19.99,24.99,24.99,19.99,24.99,24.99,24.99]),
 example("The Talos Principle 2",7.49,24.99,[24.99,14.99,24.99,12.49,24.99,9.99,24.99,9.99,24.99,7.49,24.99,24.99],"Humble Store"),
 example("RoboCop: Rogue City",3.49,34.99,[34.99,12.49,34.99,9.99,34.99,6.99,34.99,3.49,34.99,3.49,34.99,3.49],"Fanatical"),
 example("Steelrising",4.49,44.99,[44.99,4.49,44.99,4.49,44.99,4.49,44.99,4.49,44.99,4.49,44.99,4.49],"Fanatical"),
 example("WRC Generations",3.99,39.99,[39.99,3.99,39.99,3.99,39.99,3.99,39.99,3.99,39.99,3.99,39.99,3.99]),
 example("Beholder",.89,8.99,[8.99,.89,.89,8.99,.89,.89,8.99,.89,8.99,.89,.89,8.99]),
 example("Anomaly: Warzone Earth",.69,6.99,[6.99,.69,.69,6.99,.69,.69,6.99,.69,6.99,.69,.69,.69],"GOG"),
 example("Baldur's Gate 3",49.99,49.99,[49.99,44.99,49.99,39.99,49.99,39.99,49.99,39.99,49.99,39.99,49.99,49.99]),
 example("Clair Obscur: Expedition 33",34.99,39.99,[39.99,39.99,39.99,34.99,39.99,31.99,39.99,31.99,39.99,31.99,39.99,39.99]),
];
