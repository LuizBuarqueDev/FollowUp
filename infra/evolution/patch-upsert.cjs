const fs = require("node:fs");

// The pinned Evolution image uses the same compiled handler entry in both bundles.
const entry = '"messages.upsert":async({messages:e,type:t,requestId:o},i)=>{try{for(let n of e){';
const guard = 'if(!await (await import("/evolution/followup/group-scope.cjs")).default.allowsGroupUpsert(this.prismaRepository,this.instanceId,this.instance.name,n?.key))continue;';
const listener = '.listen(o.PORT,()=>p.log(o.TYPE.toUpperCase()';
const loopback = process.argv.includes("--loopback");

for (const path of ["/evolution/dist/main.js", "/evolution/dist/main.mjs"]) {
  const source = fs.readFileSync(path, "utf8");
  const location = source.indexOf(entry);
  if (location < 0 || source.indexOf(entry, location + entry.length) >= 0) {
    throw new Error(`Expected one message handler in ${path}; check the pinned Evolution release`);
  }
  let patched = source.replace(entry, `${entry}${guard}`);
  if (loopback) {
    const address = patched.indexOf(listener);
    if (address < 0 || patched.indexOf(listener, address + listener.length) >= 0) {
      throw new Error(`Expected one HTTP listener in ${path}; check the pinned Evolution release`);
    }
    patched = patched.replace(listener, listener.replace("o.PORT,", 'o.PORT,"127.0.0.1",'));
  }
  fs.writeFileSync(path, patched);
}
