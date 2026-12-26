// Packs the overlay for Windows from an unzipped Electron release.
//   node overlay/package.mjs <electron folder> <output folder>
// Needs (installed in overlay/): @electron/asar, resedit, koffi and its win32-x64 library.
import {createPackageWithOptions} from "@electron/asar";
import * as ResEdit from "resedit";
import {cpSync,existsSync,mkdirSync,readdirSync,readFileSync,rmSync,writeFileSync,mkdtempSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {join} from "node:path";
import {tmpdir} from "node:os";

const here=fileURLToPath(new URL("./",import.meta.url)),[runtime,out]=process.argv.slice(2);
if(!runtime||!out)throw new Error("Usage: node overlay/package.mjs <electron folder> <output folder>");
const pkg=JSON.parse(readFileSync(join(here,"package.json"),"utf8")),name=pkg.productName;

rmSync(out,{recursive:true,force:true});mkdirSync(join(out,"locales"),{recursive:true});
const exe=readdirSync(runtime).find(f=>f.endsWith(".exe"));
for(const f of readdirSync(runtime))if(!["resources","locales",exe].includes(f))cpSync(join(runtime,f),join(out,f),{recursive:true});
for(const f of ["en-GB.pak","en-US.pak"])cpSync(join(runtime,"locales",f),join(out,"locales",f)); // the overlay is English only

// The app itself, with only the Windows build of its one native library.
const app=mkdtempSync(join(tmpdir(),"overlay-")),mods=join(here,"node_modules");
for(const f of ["src","assets"])cpSync(join(here,f),join(app,f),{recursive:true});
writeFileSync(join(app,"package.json"),JSON.stringify({name:pkg.name,productName:name,version:pkg.version,main:pkg.main,license:pkg.license}));
for(const f of ["package.json","index.js","index.cjs","indirect.js","indirect.cjs","LICENSE.txt"])if(existsSync(join(mods,"koffi",f)))cpSync(join(mods,"koffi",f),join(app,"node_modules","koffi",f));
cpSync(join(mods,"koffi","src"),join(app,"node_modules","koffi","src"),{recursive:true,filter:p=>!/\.(hh|cc|S|asm|inc|def|txt)$/.test(p)});
cpSync(join(mods,"@koromix","koffi-win32-x64"),join(app,"node_modules","@koromix","koffi-win32-x64"),{recursive:true,filter:p=>!p.endsWith(".lib")});
mkdirSync(join(out,"resources"));
await createPackageWithOptions(app,join(out,"resources","app.asar"),{unpack:"**/*.node"});
rmSync(app,{recursive:true,force:true});

// Name, version and icon as shown by Windows.
const file=ResEdit.NtExecutable.from(readFileSync(join(runtime,exe)),{ignoreCert:true}),res=ResEdit.NtExecutableResource.from(file);
const icon=ResEdit.Data.IconFile.from(readFileSync(join(here,"assets","icon.ico")));
const groups=ResEdit.Resource.IconGroupEntry.fromEntries(res.entries);
ResEdit.Resource.IconGroupEntry.replaceIconsForResource(res.entries,groups[0]?.id??1,groups[0]?.lang??1033,icon.icons.map(i=>i.data));
const info=ResEdit.Resource.VersionInfo.fromEntries(res.entries)[0],[a,b,c]=pkg.version.split(".").map(Number);
info.setFileVersion(a,b,c,0,1033);info.setProductVersion(a,b,c,0,1033);
for(const lang of info.getAllLanguagesForStringValues())info.setStringValues(lang,{ProductName:name,FileDescription:name,InternalName:name,OriginalFilename:name+".exe",CompanyName:"Tom White",LegalCopyright:"MIT licence. Contains Electron."});
info.outputToResourceEntries(res.entries);res.outputResource(file);
writeFileSync(join(out,name+".exe"),Buffer.from(file.generate()));
console.log("Overlay packed: "+out);
