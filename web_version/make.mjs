import fs from 'fs';import {buildSync} from 'esbuild';
const b=buildSync({entryPoints:['game.js'],bundle:true,minify:true,format:'iife',write:false,target:'es2020'}).outputFiles[0].text.replace(/<\/script/g,'<\\/script');
const map=JSON.parse(fs.readFileSync('pk/map.json'));for(const k in map)map[k]=map[k].slice(3);const files={};for(const f of fs.readdirSync('pk'))if(f!=='map.json')files[f]=fs.readFileSync('pk/'+f).toString('base64');
const d=JSON.stringify({map,files,scene:JSON.parse(fs.readFileSync('scene.json'))}).replace(/</g,'\\u003c');
let h=fs.readFileSync('page.html','utf8').replace('/*DATA*/',()=>d).replace('/*JS*/',()=>b);fs.mkdirSync('../build',{recursive:true});fs.writeFileSync('../build/black_site_13_play.html',h);console.log('MB',h.length/1e6)
