const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const {account} = vm.runInNewContext(fs.readFileSync(__dirname+'/js/results.js','utf8')+'\nPerformanceBoard');
const rows = [0,0,5,0,10].map((paid,i)=>({period:String(i),entrants:{
    demo:{paid,reds:6,blues:paid>0?1:0,tiers:paid===5?[6]:paid?[5]:[]}
}}));
rows.splice(1,0,{period:'skip', entrants:{}});
const values = account(rows,'demo');
assert.equal(values.cost,50);
assert.equal(values.paid,15);
assert.equal(values.net,-35);
assert.equal(values.red,1.2);
assert.equal(values.blue,.08);
assert.equal(values.best,5);
assert.equal(values.longest,2);
assert.equal(values.bills.at(-1).net,-35);
rows[3].entrants.demo.paid=null;
const missing = account(rows,'demo');
assert.equal(missing.net,null);
assert.equal(missing.roi,null);
assert.equal(missing.bills.at(-1).net,null);
console.log('PASS: 5 tickets per draw, missed periods, tiers, streak, missing money and running balance');
