// Compare only complete, pre-draw v5 cohorts, paired by draw.
const Arena = (() => {
    const ids = ['gpt-4o', 'claude-sonnet-4-6', 'gemini-3.8-flash', 'deepseek-v4-flash', 'algorithm', 'random'];
    const mean = values => values.reduce((sum, n) => sum + n, 0) / values.length;

    function cohort(record, draw) {
        if (!draw || !Array.isArray(draw.red_balls) || draw.red_balls.length !== 6 ||
            new Set(draw.red_balls).size !== 6 || !draw.blue_ball || draw.period !== record.target_period || record.generator_version !== '5.0' || record.status !== 'complete' ||
            record.data_source === 'random_simulation' || record.prediction_date !== draw.date ||
            !(Date.parse(record.generated_at) < Date.parse(draw.date + 'T21:15:00+08:00')) ||
            record.models?.length !== 4 || record.controls?.length !== 2) return null;
        const members = [...record.models, ...record.controls];
        const rows = new Map();
        for (const member of members) {
            if (!ids.includes(member.model_id) || rows.has(member.model_id) ||
                (ids.indexOf(member.model_id) < 4 && (member.validation_status !== 'passed' ||
                    member.target_period !== record.target_period)) ||
                member.data_source === 'random_simulation' || member.predictions?.length !== 5) return null;
            const prizes = Array(6).fill(0);
            const seen = new Set();
            let red = 0, blue = 0, triple = 0;
            for (const group of member.predictions) {
                const balls = group.red_balls;
                if (!Array.isArray(balls) || balls.length !== 6 || new Set(balls).size !== 6 ||
                    !balls.every(b => /^(0[1-9]|[12]\d|3[0-3])$/.test(b)) ||
                    !/^(0[1-9]|1[0-6])$/.test(group.blue_ball)) return null;
                seen.add([...balls].sort().join(','));
                const r = balls.filter(b => draw.red_balls.includes(b)).length;
                const b = +(group.blue_ball === draw.blue_ball);
                red += r;
                blue += b;
                triple += +(r >= 3);
                const tier = (b ? [6,6,6,5,4,3,1] : [0,0,0,0,5,4,2])[r];
                if (tier) prizes[tier-1]++;
            }
            if (seen.size !== 5) return null;
            rows.set(member.model_id, {name: member.model_name, red: red/5, blue, triple, prizes});
        }
        return rows;
    }

    function interval(values) {
        // Paired, per-draw t interval. Conservative critical value within each band.
        const n = values.length;
        if (n < 30) return '待满 30 期';
        const avg = mean(values);
        const se = Math.sqrt(values.reduce((s,v) => s + (v-avg)**2, 0) / (n*(n-1)));
        const margin = (n >= 100 ? 1.985 : 2.046) * se;
        return '[' + (avg-margin).toFixed(2) + ', ' + (avg+margin).toFixed(2) + ']';
    }

    function summarize(history, draws, limit) {
        const results = new Map(draws.map(d => [d.period, d]));
        const entries = new Map();
        for (const record of history) {
            const period = record.target_period;
            const rows = cohort(record, results.get(period) || record.actual_result);
            if (rows) entries.set(period, rows);
        }
        const periods = [...entries.keys()].sort().reverse().slice(0, limit);
        const sample = periods.map(p => entries.get(p));
        if (!sample.length) return {periods, ranking: []};
        const ranking = ids.map(id => {
            const rows = sample.map(s => s.get(id));
            const diffs = sample.map(s => s.get(id).red - s.get('random').red);
            const percent = field => (mean(rows.map(r => r[field])) * 20).toFixed(1) + '%';
            return {name: rows[0].name, red: mean(rows.map(r => r.red)), blue: percent('blue'),
                triple: percent('triple'), delta: mean(diffs), ci: id === 'random' ? '基准' : interval(diffs),
                prizes: Array.from({length:6}, (_,i) => rows.reduce((s,r) => s+r.prizes[i],0))};
        }).sort((a,b) => b.red-a.red);
        return {periods, ranking};
    }

    function mount(history, draws) {
        const selector = document.getElementById('arenaWindow');
        function render() {
            const {periods, ranking} = summarize(history, draws, Number(selector.value));
            document.getElementById('arenaStatus').textContent = periods.length ?
                periods.at(-1) + ' — ' + periods[0] + ' 期 · 共同参赛 ' + periods.length + ' 期 · 每方 ' + 5*periods.length + ' 组' :
                '等待首期完整的 5.0 开奖记录。旧版、缺席和开奖后补录均不计分。';
            const table = document.getElementById('arenaTable');
            table.hidden = !periods.length;
            const body = table.tBodies[0];
            body.replaceChildren();
            for (const row of ranking) {
                const tr = body.insertRow();
                for (const value of [row.name, row.red.toFixed(2), row.blue, row.triple,
                    (row.delta > 0 ? '+' : '') + row.delta.toFixed(2), row.ci, row.prizes.join(' / ')]) {
                    tr.insertCell().textContent = value;
                }
            }
        }
        selector.onchange = render;
        render();
    }
    return {mount, summarize};
})();
