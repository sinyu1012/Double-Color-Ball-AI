const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const vm = require('node:vm');
const arena = vm.runInNewContext(readFileSync(__dirname + '/js/arena.js', 'utf8') + '\nArena');
const ids = ['gpt-4o', 'claude-sonnet-4-6', 'gemini-3.8-flash', 'deepseek-v4-flash', 'algorithm', 'random'];
function fixture(period) {
    const draw = {period, date:'2026-12-13', red_balls:['01','02','03','04','05','06'], blue_ball:'02'};
    const members = ids.map(id => ({
        model_id:id, model_name:id, validation_status:'passed', target_period:period,
        predictions:Array.from({length:5}, (_,i) => ({
            red_balls:['01','02','03','04','05',String(6+i).padStart(2,'0')],
            blue_ball:id === 'random' ? '01' : '02'
        }))
    }));
    return {target_period:period, prediction_date:draw.date, generated_at:draw.date+'T13:14:59Z',
        status:'complete', generator_version:'5.0', actual_result:draw,
        models:members.slice(0,4), controls:members.slice(4)};
}
const records = Array.from({length:105}, (_,i) => fixture(String(26001+i)));
const first = records[0];
for (const change of [{data_source:'random_simulation'}, {generator_version:'4.2'}, {controls:[]},
    {status:'partial'}, {generated_at:'2026-12-13T13:15:00Z'}, {models:[first.models[0]]}]) {
    assert.equal(arena.summarize([{...first,...change}], [], 30).ranking.length, 0);
}
const single = arena.summarize([first,first], [], 30);
assert.equal(single.periods.length, 1);
assert.equal(single.ranking.length, 6);
assert.equal(single.ranking[0].red, 5.2);
assert.equal(single.ranking[0].prizes.join(','), '1,0,4,0,0,0');
assert.equal(single.ranking[5].prizes.join(','), '0,1,0,4,0,0');
assert.equal(single.ranking[0].ci, '待满 30 期');
assert.equal(arena.summarize(records, [], 30).ranking[0].ci, '[0.00, 0.00]');
for (const n of [30,100,Infinity]) {
    const {periods} = arena.summarize(records, [], n);
    assert.equal(periods.length, Math.min(n,105));
    assert.equal(periods[0], '26105');
}
console.log('Arena checks passed');
