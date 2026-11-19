const fs = require('fs');
const path = require('path');
const sharp = require('sharp');

async function main() {
  const dir = __dirname;
  for (const name of fs.readdirSync(dir).filter(name => name.endsWith('.svg')).sort()) {
    const dest = path.join(dir, name.replace(/\.svg$/, '.png'));
    await sharp(path.join(dir, name), { density: 110 }).png().toFile(dest);
    console.log(path.basename(dest));
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
