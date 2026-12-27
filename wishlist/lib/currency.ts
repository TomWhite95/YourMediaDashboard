// Which currency prices are in. One wishlist belongs to one person, so there is one choice for all of it.
// cc: the Steam store to ask. scale: roughly how many of it make a pound, only for the "how cheap is it" part of a score and for limits.
import type {Game} from "./scoring";
import type {ManualBundle} from "./manual-history";
type Info={name:string;cc:string;locale:string;scale:number;sign:string;whole?:boolean};
export const CURRENCIES={
 GBP:{name:"British pound",cc:"gb",locale:"en-GB",scale:1,sign:"£"},
 EUR:{name:"Euro",cc:"de",locale:"en-IE",scale:1.15,sign:"€"},
 USD:{name:"US dollar",cc:"us",locale:"en-US",scale:1.3,sign:"$"},
 PLN:{name:"Polish złoty",cc:"pl",locale:"pl-PL",scale:5,sign:"zł"},
 CAD:{name:"Canadian dollar",cc:"ca",locale:"en-CA",scale:1.8,sign:"CDN$"},
 AUD:{name:"Australian dollar",cc:"au",locale:"en-AU",scale:2,sign:"A$"},
 NZD:{name:"New Zealand dollar",cc:"nz",locale:"en-NZ",scale:2.2,sign:"NZ$"},
 CHF:{name:"Swiss franc",cc:"ch",locale:"de-CH",scale:1.15,sign:"CHF"},
 NOK:{name:"Norwegian krone",cc:"no",locale:"nb-NO",scale:14,sign:"kr"},
 BRL:{name:"Brazilian real",cc:"br",locale:"pt-BR",scale:7,sign:"R$"},
 MXN:{name:"Mexican peso",cc:"mx",locale:"es-MX",scale:24,sign:"Mex$"},
 JPY:{name:"Japanese yen",cc:"jp",locale:"ja-JP",scale:190,sign:"¥",whole:true},
 KRW:{name:"South Korean won",cc:"kr",locale:"ko-KR",scale:1800,sign:"₩",whole:true},
 CNY:{name:"Chinese yuan",cc:"cn",locale:"zh-CN",scale:9,sign:"¥"},
 HKD:{name:"Hong Kong dollar",cc:"hk",locale:"en-HK",scale:10,sign:"HK$"},
 TWD:{name:"New Taiwan dollar",cc:"tw",locale:"zh-TW",scale:40,sign:"NT$",whole:true},
 SGD:{name:"Singapore dollar",cc:"sg",locale:"en-SG",scale:1.7,sign:"S$"},
 INR:{name:"Indian rupee",cc:"in",locale:"en-IN",scale:110,sign:"₹"},
 IDR:{name:"Indonesian rupiah",cc:"id",locale:"id-ID",scale:21000,sign:"Rp",whole:true},
 MYR:{name:"Malaysian ringgit",cc:"my",locale:"ms-MY",scale:6,sign:"RM"},
 PHP:{name:"Philippine peso",cc:"ph",locale:"en-PH",scale:75,sign:"₱"},
 THB:{name:"Thai baht",cc:"th",locale:"th-TH-u-nu-latn-ca-gregory",scale:45,sign:"฿"},
 VND:{name:"Vietnamese dong",cc:"vn",locale:"vi-VN",scale:33000,sign:"₫",whole:true},
 ZAR:{name:"South African rand",cc:"za",locale:"en-ZA",scale:24,sign:"R"},
 UAH:{name:"Ukrainian hryvnia",cc:"ua",locale:"uk-UA",scale:55,sign:"₴"},
 ILS:{name:"Israeli shekel",cc:"il",locale:"en-IL",scale:4.7,sign:"₪"},
 SAR:{name:"Saudi riyal",cc:"sa",locale:"en-SA",scale:5,sign:"SR"},
 AED:{name:"UAE dirham",cc:"ae",locale:"en-AE",scale:4.8,sign:"AED"},
 KWD:{name:"Kuwaiti dinar",cc:"kw",locale:"en-KW",scale:.4,sign:"KD"},
 QAR:{name:"Qatari riyal",cc:"qa",locale:"en-QA",scale:4.8,sign:"QR"},
 KZT:{name:"Kazakhstani tenge",cc:"kz",locale:"ru-KZ",scale:680,sign:"₸",whole:true},
 CLP:{name:"Chilean peso",cc:"cl",locale:"es-CL",scale:1200,sign:"CLP$",whole:true},
 COP:{name:"Colombian peso",cc:"co",locale:"es-CO",scale:5200,sign:"COL$",whole:true},
 PEN:{name:"Peruvian sol",cc:"pe",locale:"es-PE",scale:4.7,sign:"S/"},
 CRC:{name:"Costa Rican colón",cc:"cr",locale:"es-CR",scale:650,sign:"₡",whole:true},
 UYU:{name:"Uruguayan peso",cc:"uy",locale:"es-UY",scale:52,sign:"$U",whole:true}
} satisfies Record<string,Info>;
export type Currency=keyof typeof CURRENCIES;
export const isCurrency=(v:unknown):v is Currency=>typeof v==="string"&&Object.hasOwn(CURRENCIES,v);
let now:Currency="GBP";
export const currency=():Currency=>now;
export const setCurrency=(v:unknown):Currency=>{if(isCurrency(v))now=v;return now};
export const region=():Info=>CURRENCIES[now];
export const flag=(c:Currency=now)=>c==="EUR"?"🇪🇺":[...CURRENCIES[c].cc.toUpperCase()].map(x=>String.fromCodePoint(0x1f1a5+x.charCodeAt(0))).join("");
export const money=(n:number|null|undefined,c:Currency=now)=>n===null||n===undefined?"—":new Intl.NumberFormat(CURRENCIES[c].locale,{style:"currency",currency:c,...((CURRENCIES[c] as Info).whole?{minimumFractionDigits:0,maximumFractionDigits:0}:{minimumFractionDigits:2,maximumFractionDigits:2})}).format(n);
// The largest price that is believed, in hundredths, and the largest budget.
export const MOST_HUNDREDTHS=()=>Math.round(100000*100*Math.max(1,region().scale));
export const mostBudget=()=>{const n=1000*Math.max(1,region().scale),step=10**Math.floor(Math.log10(n));return Math.round(n/step)*step};

// A likely choice for somebody new: what the browser's own language and time zone say.
export function guess(languages:readonly string[]=[],zone=""):Currency{
 const by=new Map<string,Currency>(Object.entries(CURRENCIES).map(([k,v])=>[v.cc,k as Currency])),euro=["at","be","bg","cy","ee","es","fi","fr","gr","hr","ie","it","lt","lu","lv","mt","nl","pt","si","sk","cz","dk","hu","ro","se","is"];
 const zones:Record<string,Currency>={"Europe/London":"GBP","Europe/Warsaw":"PLN","Europe/Zurich":"CHF","Europe/Oslo":"NOK","Europe/Kyiv":"UAH","Europe/Kiev":"UAH","Asia/Tokyo":"JPY","Asia/Seoul":"KRW","America/Toronto":"CAD","America/Vancouver":"CAD","America/Sao_Paulo":"BRL","America/Mexico_City":"MXN","Asia/Kolkata":"INR","Asia/Calcutta":"INR","Asia/Singapore":"SGD","Pacific/Auckland":"NZD","Africa/Johannesburg":"ZAR"};
 if(zones[zone])return zones[zone];if(zone.startsWith("Australia/"))return "AUD";
 for(const l of languages){const place=l.split("-").at(-1)!.toLowerCase();if(l.includes("-")&&by.has(place)&&place!=="us"&&place!=="gb")return by.get(place)!;if(l.includes("-")&&euro.includes(place))return "EUR"}
 if(zone.startsWith("Europe/"))return "EUR";
 return languages.some(l=>/-GB$/i.test(l))?"GBP":"USD";
}

// ---- changing it. Prices can't be converted: a sale in pounds is not the same sale in złoty. So each currency keeps its own record,
// which comes back when that currency is chosen again.
const PRICES=["price","regular","history","allTimeLow","allTimeLowDate","coverageStart","historyPartial","historyLastEventDate","lastHistorySync","changedAt","steamAppObservations","steamPriceProvider","steamPriceAudit","legacySteamAppHistory","packageObservations","packageArchives","priceNote","available","updated"] as const;
type Kept=Record<string,unknown>;
export function gameIn(game:Game,to:Currency):Game{
 const from=isCurrency(game.currency)?game.currency:"GBP";if(from===to)return {...game,currency:to};
 const kept:Kept={};for(const k of PRICES)if(game[k]!==undefined)kept[k]=game[k];
 if(game.gog)kept.gog={price:game.gog.price,regular:game.gog.regular,checkedAt:game.gog.checkedAt};
 const others={...game.otherCurrencies,[from]:kept},back=others[to] as Kept|undefined;delete others[to];
 const out:Kept={...game,currency:to,otherCurrencies:others};for(const k of PRICES)delete out[k];delete out.gogCheckedAt;delete out.gogPriceNote;
 Object.assign(out,{price:null,regular:null,history:[],allTimeLow:null});
 if(back){const {gog,...rest}=back;Object.assign(out,rest)}
 if(game.gog)out.gog={...game.gog,price:null,regular:null,checkedAt:"",...(back?.gog as object|undefined)};
 return out as unknown as Game;
}
export function manualIn(bundle:ManualBundle,to:Currency):ManualBundle{
 const {currency:was,otherCurrencies,...mine}=bundle,from=isCurrency(was)?was:"GBP";if(from===to)return {...bundle,currency:to};
 const others={...otherCurrencies,[from]:mine},back=others[to] as ManualBundle|undefined;delete others[to];
 return {...back,currency:to,otherCurrencies:others};
}

// ---- reading prices that somebody pasted
const escape=(s:string)=>s.replace(/[.*+?^${}()|[\]\\/]/g,"\\$&");
const comma=()=>/,\d/.test(new Intl.NumberFormat(region().locale).format(1.5));
// "1.234,56 zł" and "4,99 €" the way the rest reads numbers: 1234.56 and 4.99. Pounds are left exactly as they are.
export const plainNumbers=(s:string)=>now==="GBP"?s:s.replace(/(\d{1,3}(?:[ .\u00a0\u202f]\d{3})+),(\d{2})(?!\d)/g,(_,a,b)=>a.replace(/\D/g,"")+"."+b).replace(comma()||now==="EUR"?/(\d),(\d{2})(?![\d,])/g:/$^/g,"$1.$2");
export const mark=()=>`(?:${[now,region().sign,...(now==="PLN"?["zl"]:now==="USD"?["US$"]:[])].map(escape).join("|")})`;
export const foreign=()=>{
 const signs=[...new Set(Object.values(CURRENCIES).map(c=>c.sign))].filter(s=>s!==region().sign&&!region().sign.endsWith(s)&&!/^[A-Za-z]{1,3}$/.test(s)).sort((a,b)=>b.length-a.length).map(escape);
 const codes=[...Object.keys(CURRENCIES),"RUB","SEK","DKK","TRY","ARS"].filter(c=>c!==now).join("|");
 return new RegExp(`(?:${signs.join("|")}|\\b(?:${codes})\\s*)\\s*\\d[\\d,.]*|\\d[\\d,.]*\\s*(?:\\b(?:${codes})\\b|${signs.join("|")})`,"gi");
};
