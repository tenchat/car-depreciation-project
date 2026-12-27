/* ==========================================================================
   AUTORESIDUAL LAB · 5-Tab Interactive Scientific Workbench Engine
   ========================================================================== */

(function () {
  'use strict';

  let DATA = null;
  let BRANDS_LIST = [];
  let STATIC_MODE = false;
  let STATIC_BRAND_CURVES = {};
  let STATIC_SAMPLES = [];
  let LAST_SAMPLES = [];
  let charts = {};
  let searchTimer = null;

  const ENERGY_SCENES = {
    home:    { ice: 0.62, hev: 0.34, bev: 0.12, label: '油 ¥0.62 · 混 ¥0.34 · 电 ¥0.12 /km' },
    public:  { ice: 0.62, hev: 0.34, bev: 0.24, label: '油 ¥0.62 · 混 ¥0.34 · 电 ¥0.24 /km' },
    highoil: { ice: 0.78, hev: 0.42, bev: 0.15, label: '油 ¥0.78 · 混 ¥0.42 · 电 ¥0.15 /km' }
  };

  const state = {
    activeTab: 'curves',
    theme: 'light',
    tier: 'all',
    curveMode: 'curve',
    showFit: true,
    showBand: true,
    selectedYearIdx: 2, // default 3年
    statView: 'box',
    boxYear: 'y1',
    heatEnergy: 'BEV',
    brandCamp: 'all',
    brandA: '丰田',
    brandB: '日产',
    simScene: 'home',
    simView: 'trajectory',
    sampleEnergy: 'all',
    sampleTier: 'all',
    sampleQuery: '',
    sampleSort: 'retention_rate_pct',
    sampleDir: 'desc',
    samplePage: 1
  };

  function pal() {
    const dark = state.theme === 'dark';
    return {
      dark,
      ice: dark ? '#60A5FA' : '#1E40AF',
      iceSoft: dark ? 'rgba(96, 165, 250, 0.16)' : 'rgba(30, 64, 175, 0.09)',
      hev: dark ? '#A78BFA' : '#6D28D9',
      hevSoft: dark ? 'rgba(167, 139, 250, 0.16)' : 'rgba(109, 40, 217, 0.09)',
      bev: dark ? '#2DD4BF' : '#0D9488',
      bevSoft: dark ? 'rgba(45, 212, 191, 0.16)' : 'rgba(13, 148, 136, 0.10)',
      gap: dark ? '#FB923C' : '#C2410C',
      gapSoft: dark ? 'rgba(251, 146, 60, 0.18)' : 'rgba(194, 65, 12, 0.12)',
      ink: dark ? '#EEF4FB' : '#0F172A',
      muted: dark ? '#8CA4C4' : '#64748B',
      grid: dark ? 'rgba(148, 184, 230, 0.10)' : 'rgba(15, 23, 42, 0.07)',
      axis: dark ? 'rgba(148, 184, 230, 0.24)' : 'rgba(15, 23, 42, 0.18)',
      bgTip: dark ? 'rgba(15, 26, 45, 0.96)' : 'rgba(255, 255, 255, 0.98)',
      bdTip: dark ? 'rgba(148, 184, 230, 0.24)' : '#CBD5E1'
    };
  }

  function tip(p) {
    return {
      backgroundColor: p.bgTip,
      borderColor: p.bdTip,
      borderWidth: 1,
      padding: [10, 13],
      textStyle: { color: p.ink, fontFamily: 'Inter, Noto Sans SC, sans-serif', fontSize: 13 },
      extraCssText: 'border-radius: 8px; box-shadow: 0 10px 26px rgba(15,23,42,0.14);'
    };
  }

  function ensureChart(key, elId) {
    if (!charts[key]) {
      charts[key] = echarts.init(document.getElementById(elId));
    }
    return charts[key];
  }

  function renderMath(elOrId, tex, displayMode = false) {
    const el = typeof elOrId === 'string' ? document.getElementById(elOrId) : elOrId;
    if (!el) return;
    if (window.katex) {
      try {
        window.katex.render(tex, el, { displayMode, throwOnError: false, strict: false });
        return;
      } catch (e) { /* fallback below */ }
    }
    el.textContent = tex;
  }

  function mathHTML(tex) {
    if (window.katex) {
      try {
        return window.katex.renderToString(tex, { displayMode: false, throwOnError: false, strict: false });
      } catch (e) { /* fallback */ }
    }
    return tex;
  }

  /* ------------------------------------------------------------------------
     Tab Switching (Clean Single-Focus Workspace)
     ------------------------------------------------------------------------ */
  function switchTab(tabId) {
    state.activeTab = tabId;
    document.querySelectorAll('.tab-btn').forEach(btn => {
      const on = btn.getAttribute('data-tab') === tabId;
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-selected', String(on));
    });
    document.querySelectorAll('.tab-panel').forEach(panel => {
      panel.classList.toggle('active', panel.id === `panel-${tabId}`);
    });

    // Render and resize charts lazily on tab reveal
    requestAnimationFrame(() => {
      if (tabId === 'curves') {
        renderCurveChart();
        charts.main && charts.main.resize();
      } else if (tabId === 'stats') {
        renderStatLeft();
        renderHeatmap();
        charts.statLeft && charts.statLeft.resize();
        charts.heat && charts.heat.resize();
      } else if (tabId === 'brands') {
        renderBrandMatrix();
        loadBrandCompare();
        charts.brand && charts.brand.resize();
        charts.brandCmp && charts.brandCmp.resize();
      } else if (tabId === 'simulator') {
        updateSimulator();
        charts.sim && charts.sim.resize();
      } else if (tabId === 'explorer') {
        loadSamples();
      }
    });
  }

  /* ------------------------------------------------------------------------
     TAB 1: Curves + Interactive Year Inspector + Fit/Band Toggles
     ------------------------------------------------------------------------ */
  function hydrateKPIs() {
    const { meta, kpi } = DATA;
    document.getElementById('dbChip').innerHTML = `<span class="db-dot"></span><span>${meta.clean_sample_count.toLocaleString()} 实采</span>`;
    document.getElementById('kpiClean').textContent = meta.clean_sample_count.toLocaleString();
    document.getElementById('kpiRaw').textContent = `原始爬数 ${meta.raw_crawled_count.toLocaleString()} 条`;
    document.getElementById('kpiIce').textContent = `${kpi.ice_y3_rate.toFixed(1)}%`;
    document.getElementById('kpiIceMeta').innerHTML = `${mathHTML(`t_{0.5}=${kpi.ice_half_life}\\text{年}`)} · ${mathHTML(`R^2=${kpi.ice_fit_r2.toFixed(3)}`)}`;
    document.getElementById('kpiHev').textContent = `${kpi.hev_y3_rate.toFixed(1)}%`;
    document.getElementById('kpiHevMeta').innerHTML = `领先燃油 ${mathHTML(`+${(kpi.hev_y3_rate - kpi.ice_y3_rate).toFixed(1)}\\text{ pp}`)}`;
    document.getElementById('kpiBev').textContent = `${kpi.bev_y3_rate.toFixed(1)}%`;
    document.getElementById('kpiBevMeta').innerHTML = `${mathHTML(`t_{0.5}=${kpi.bev_half_life}\\text{年}`)} · ${mathHTML(`-${kpi.gap_y3_ice_bev.toFixed(1)}\\text{ pp}`)}`;

    document.getElementById('statChipT').innerHTML = mathHTML(`t = ${kpi.y3_welch_t.toFixed(2)},\\; p < 0.001`);
    document.getElementById('statChipOls').innerHTML = mathHTML(`\\mathrm{OLS}\\ R^2 = ${kpi.ols_r2.toFixed(3)}`);
    document.getElementById('statChipRf').innerHTML = mathHTML(`\\mathrm{RF\\ CV}\\ R^2 = ${kpi.rf_cv_r2.toFixed(3)}`);
  }

  function updateYearReadout() {
    const d = DATA.curves_by_tier[state.tier];
    const i = state.selectedYearIdx;
    document.querySelectorAll('.yr-pill').forEach(b => b.classList.toggle('active', Number(b.getAttribute('data-yr')) === i));
    const iceV = d.ICE.means[i];
    const hevV = d.HEV_PHEV.means[i];
    const bevV = d.BEV.means[i];
    const gapV = iceV - bevV;
    document.getElementById('yrIce').textContent = `${iceV.toFixed(1)}%`;
    document.getElementById('yrHev').textContent = `${hevV.toFixed(1)}%`;
    document.getElementById('yrBev').textContent = `${bevV.toFixed(1)}%`;
    document.getElementById('yrGap').textContent = `${gapV >= 0 ? '+' : ''}${gapV.toFixed(1)} pp`;
  }

  function renderCurveChart() {
    const chart = ensureChart('main', 'depreciationChart');
    const p = pal();
    const d = DATA.curves_by_tier[state.tier];
    const ages = d.ages.map(a => `${a}年`);

    // Update formula strip with real KaTeX typesetting
    const setF = (id, node) => {
      const f = node.fit;
      const aNorm = (f.a / 100).toFixed(3);
      const bVal = f.b.toFixed(3);
      const cNorm = (f.c / 100).toFixed(3);
      renderMath(`${id}Eq`, `R(t) = ${aNorm}\\,e^{-${bVal}t} + ${cNorm}`);
      renderMath(`${id}R2`, `R^2 = ${f.r2.toFixed(3)}`);
      document.getElementById(`${id}Half`).innerHTML = `半衰期 ${mathHTML(`t_{0.5} = ${f.half_life ? f.half_life : '>8'}\\text{年}`)}`;
      document.getElementById(`${id}Rmse`).innerHTML = mathHTML(`\\mathrm{RMSE} = ${f.rmse.toFixed(2)}`);
    };
    setF('fitIce', d.ICE);
    setF('fitHev', d.HEV_PHEV);
    setF('fitBev', d.BEV);
    updateYearReadout();

    // Hide toggle buttons when not in curve mode
    document.getElementById('toggleFitBtn').style.display = state.curveMode === 'curve' ? 'inline-flex' : 'none';
    document.getElementById('toggleBandBtn').style.display = state.curveMode === 'curve' ? 'inline-flex' : 'none';

    let opt;
    if (state.curveMode === 'curve') {
      document.getElementById('curveTitle').textContent = `1–8 年保值率衰减曲线 · ${d.label} (n=${d.n.toLocaleString()})`;
      const series = [];

      if (state.showBand) {
        const iceSpan = d.ICE.q75.map((v, i) => Number((v - d.ICE.q25[i]).toFixed(2)));
        const bevSpan = d.BEV.q75.map((v, i) => Number((v - d.BEV.q25[i]).toFixed(2)));
        series.push(
          { name: '_il', type: 'line', data: d.ICE.q25, stack: 'ib', smooth: 0.25, symbol: 'none', lineStyle: { opacity: 0 }, silent: true },
          { name: '_is', type: 'line', data: iceSpan, stack: 'ib', smooth: 0.25, symbol: 'none', lineStyle: { opacity: 0 }, areaStyle: { color: p.iceSoft }, silent: true },
          { name: '_bl', type: 'line', data: d.BEV.q25, stack: 'bb', smooth: 0.25, symbol: 'none', lineStyle: { opacity: 0 }, silent: true },
          { name: '_bs', type: 'line', data: bevSpan, stack: 'bb', smooth: 0.25, symbol: 'none', lineStyle: { opacity: 0 }, areaStyle: { color: p.bevSoft }, silent: true }
        );
      }

      series.push(
        {
          name: '燃油车 ICE',
          type: 'line',
          data: d.ICE.means,
          smooth: 0.25,
          symbol: 'circle',
          symbolSize: 9,
          itemStyle: { color: p.ice, borderWidth: 2, borderColor: p.dark ? '#0F1A2D' : '#FFFFFF' },
          lineStyle: { color: p.ice, width: 3 },
          markLine: {
            silent: true,
            symbol: 'none',
            label: { formatter: '50% 半衰线', position: 'insideEndTop', color: p.muted, fontSize: 12 },
            lineStyle: { color: p.axis, type: 'dotted', width: 1.2 },
            data: [{ yAxis: 50 }]
          }
        },
        {
          name: '混动/插混',
          type: 'line',
          data: d.HEV_PHEV.means,
          smooth: 0.25,
          symbol: 'diamond',
          symbolSize: 9,
          itemStyle: { color: p.hev, borderWidth: 2, borderColor: p.dark ? '#0F1A2D' : '#FFFFFF' },
          lineStyle: { color: p.hev, width: 2.6, type: 'dotted' }
        },
        {
          name: '纯电车 BEV',
          type: 'line',
          data: d.BEV.means,
          smooth: 0.25,
          symbol: 'rect',
          symbolSize: 8,
          itemStyle: { color: p.bev, borderWidth: 2, borderColor: p.dark ? '#0F1A2D' : '#FFFFFF' },
          lineStyle: { color: p.bev, width: 3, type: 'dashed' }
        }
      );

      if (state.showFit) {
        series.push(
          { name: 'ICE 指数拟合', type: 'line', data: d.ICE.fit.fitted_points, smooth: 0.4, symbol: 'none', lineStyle: { color: p.ice, width: 1.4, opacity: 0.48 } },
          { name: 'BEV 指数拟合', type: 'line', data: d.BEV.fit.fitted_points, smooth: 0.4, symbol: 'none', lineStyle: { color: p.bev, width: 1.4, opacity: 0.48 } }
        );
      }

      opt = {
        animationDuration: 420,
        legend: {
          top: 0,
          right: 8,
          data: ['燃油车 ICE', '混动/插混', '纯电车 BEV'],
          textStyle: { color: p.ink, fontSize: 13 }
        },
        grid: { left: 54, right: 24, top: 38, bottom: 36 },
        tooltip: {
          ...tip(p),
          trigger: 'axis',
          formatter: (ps) => {
            const idx = ps[0].dataIndex;
            const gap = (d.ICE.means[idx] - d.BEV.means[idx]).toFixed(1);
            return `
              <div style="font-weight:700;margin-bottom:6px;">第 ${idx + 1} 年车龄</div>
              <div>燃油 ICE：<strong>${d.ICE.means[idx].toFixed(1)}%</strong> (n=${d.ICE.counts_by_age[idx]})</div>
              <div>混动/插混：<strong>${d.HEV_PHEV.means[idx].toFixed(1)}%</strong> (n=${d.HEV_PHEV.counts_by_age[idx]})</div>
              <div>纯电 BEV：<strong>${d.BEV.means[idx].toFixed(1)}%</strong> (n=${d.BEV.counts_by_age[idx]})</div>
              <div style="margin-top:6px;padding-top:5px;border-top:1px solid ${p.grid};color:${p.gap};font-weight:700;">油电剪刀差：${Number(gap) >= 0 ? '+' : ''}${gap} pp</div>
            `;
          }
        },
        xAxis: { type: 'category', data: ages, boundaryGap: false, axisLine: { lineStyle: { color: p.axis } }, axisLabel: { color: p.muted, fontSize: 13 } },
        yAxis: { type: 'value', min: 10, max: 100, interval: 15, axisLabel: { color: p.muted, fontFamily: 'JetBrains Mono, monospace', fontSize: 12, formatter: '{value}%' }, splitLine: { lineStyle: { color: p.grid } } },
        series
      };
    } else if (state.curveMode === 'marginal') {
      document.getElementById('curveTitle').textContent = `年度边际折损对比 · ${d.label}`;
      opt = {
        animationDuration: 380,
        legend: { top: 0, right: 8, textStyle: { color: p.ink, fontSize: 13 } },
        grid: { left: 54, right: 24, top: 38, bottom: 36 },
        tooltip: { ...tip(p), trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: v => `-${v} pp` },
        xAxis: { type: 'category', data: ages.map(a => `第${a}`), axisLine: { lineStyle: { color: p.axis } }, axisLabel: { color: p.muted, fontSize: 13 } },
        yAxis: { type: 'value', axisLabel: { color: p.muted, fontFamily: 'JetBrains Mono, monospace', formatter: '-{value}pp' }, splitLine: { lineStyle: { color: p.grid } } },
        series: [
          { name: '燃油 ICE', type: 'bar', data: d.ICE.marginal_drop, barMaxWidth: 18, itemStyle: { color: p.ice, borderRadius: [4, 4, 0, 0] } },
          { name: '混动/插混', type: 'bar', data: d.HEV_PHEV.marginal_drop, barMaxWidth: 18, itemStyle: { color: p.hev, borderRadius: [4, 4, 0, 0] } },
          { name: '纯电 BEV', type: 'bar', data: d.BEV.marginal_drop, barMaxWidth: 18, itemStyle: { color: p.bev, borderRadius: [4, 4, 0, 0] } }
        ]
      };
    } else {
      document.getElementById('curveTitle').textContent = `油电保值剪刀差走势 · ${d.label}`;
      opt = {
        animationDuration: 380,
        legend: { top: 0, right: 8, textStyle: { color: p.ink, fontSize: 13 } },
        grid: { left: 58, right: 24, top: 38, bottom: 36 },
        tooltip: { ...tip(p), trigger: 'axis', valueFormatter: v => `${Number(v) >= 0 ? '+' : ''}${v} pp` },
        xAxis: { type: 'category', data: ages, boundaryGap: false, axisLine: { lineStyle: { color: p.axis } }, axisLabel: { color: p.muted, fontSize: 13 } },
        yAxis: { type: 'value', axisLabel: { color: p.muted, fontFamily: 'JetBrains Mono, monospace', formatter: '{value} pp' }, splitLine: { lineStyle: { color: p.grid } } },
        series: [
          { name: '燃油 − 纯电', type: 'line', data: d.gap_ice_vs_bev, smooth: 0.3, symbolSize: 9, itemStyle: { color: p.gap }, lineStyle: { color: p.gap, width: 3 }, areaStyle: { color: p.gapSoft } },
          { name: '燃油 − 混动', type: 'line', data: d.gap_ice_vs_hev, smooth: 0.3, symbol: 'diamond', symbolSize: 8, itemStyle: { color: p.hev }, lineStyle: { color: p.hev, width: 2.4, type: 'dashed' } }
        ]
      };
    }

    chart.setOption(opt, true);
    chart.off('click');
    chart.on('click', (params) => {
      if (typeof params.dataIndex === 'number' && params.dataIndex >= 0 && params.dataIndex < 8) {
        state.selectedYearIdx = params.dataIndex;
        updateYearReadout();
      }
    });
  }

  /* ------------------------------------------------------------------------
     TAB 2: Statistical Left Panel (Box / OLS / RF) + Interactive Heatmap
     ------------------------------------------------------------------------ */
  function renderStatLeft() {
    const chart = ensureChart('statLeft', 'statLeftChart');
    const p = pal();
    const pillsEl = document.getElementById('statLeftPills');
    document.getElementById('boxYearGroup').style.display = state.statView === 'box' ? 'inline-flex' : 'none';

    if (state.statView === 'box') {
      const b = DATA.boxplots[state.boxYear];
      const ht = DATA.hypothesis_tests.find(x => x.segment === `${b.year}年车龄`) || DATA.hypothesis_tests[0];
      document.getElementById('statLeftTitle').textContent = `${b.year}年车龄保值率箱线分布`;
      pillsEl.innerHTML = `
        <span class="stat-pill">${mathHTML(`t = ${ht.welch_t.toFixed(2)}`)}</span>
        <span class="stat-pill">${mathHTML('p < 0.001^{*** }')}</span>
        <span class="stat-pill">${mathHTML(`d = ${ht.cohen_d.toFixed(2)}`)}</span>
        <span class="stat-pill">${mathHTML(`\\mathrm{IQR}_{\\text{BEV}}=${b.iqr.BEV.toFixed(1)}\\text{ vs }\\mathrm{IQR}_{\\text{ICE}}=${b.iqr.ICE.toFixed(1)}`)}</span>
      `;
      chart.setOption({
        animationDuration: 360,
        grid: { left: 50, right: 20, top: 20, bottom: 36 },
        tooltip: {
          ...tip(p),
          trigger: 'item',
          formatter: (x) => `<strong>${x.name}</strong><br/>Q3: ${x.value[4]}% · 中位: <strong>${x.value[3]}%</strong> · Q1: ${x.value[2]}%`
        },
        xAxis: { type: 'category', data: ['燃油 ICE', '混动/插混', '纯电 BEV'], axisLine: { lineStyle: { color: p.axis } }, axisLabel: { color: p.ink, fontSize: 13, fontWeight: 600 } },
        yAxis: { type: 'value', min: 10, max: 110, interval: 20, axisLabel: { color: p.muted, fontFamily: 'JetBrains Mono, monospace', formatter: '{value}%' }, splitLine: { lineStyle: { color: p.grid } } },
        series: [{
          type: 'boxplot',
          boxWidth: [34, 54],
          data: [
            { value: b.ICE,      itemStyle: { color: p.iceSoft, borderColor: p.ice, borderWidth: 2.2 } },
            { value: b.HEV_PHEV, itemStyle: { color: p.hevSoft, borderColor: p.hev, borderWidth: 2.2 } },
            { value: b.BEV,      itemStyle: { color: p.bevSoft, borderColor: p.bev, borderWidth: 2.2 } }
          ]
        }]
      }, true);
    } else if (state.statView === 'ols') {
      const ols = DATA.regression_and_rf.ols;
      document.getElementById('statLeftTitle').textContent = 'OLS 多元回归边际系数';
      pillsEl.innerHTML = `
        <span class="stat-pill">${mathHTML(`R^2 = ${ols.r2.toFixed(4)}`)}</span>
        <span class="stat-pill">${mathHTML(`F = ${ols.f_stat.toFixed(1)}`)}</span>
        <span class="stat-pill">${mathHTML(`n = ${ols.n_obs.toLocaleString()}\\;(\\mathrm{HC3})`)}</span>
      `;
      const shortMap = {
        'car_age_years': '车龄 (+1年)',
        'mileage_wan_km': '里程 (+1万km)',
        'log_msrp': '对数指导价',
        "C(energy_type, Treatment(reference='ICE'))[T.BEV]": '纯电 BEV',
        "C(energy_type, Treatment(reference='ICE'))[T.HEV_PHEV]": '混动 / 插混',
        "C(brand_camp, Treatment(reference='日系主流'))[T.德系与欧陆豪华]": '德系豪华',
        "C(brand_camp, Treatment(reference='日系主流'))[T.纯电先驱与新势力]": '纯电先驱',
        "C(brand_camp, Treatment(reference='日系主流'))[T.欧美及其他]": '欧美其他'
      };
      const items = ols.coefficients.filter(c => c.term !== 'Intercept').slice().reverse();
      chart.setOption({
        animationDuration: 360,
        grid: { left: 120, right: 48, top: 16, bottom: 34 },
        tooltip: {
          ...tip(p),
          trigger: 'axis',
          axisPointer: { type: 'shadow' },
          formatter: (ps) => {
            const c = ps[0].data.raw;
            return `<strong>${c.label}</strong><br/>β = <strong>${c.coef >= 0 ? '+' : ''}${c.coef.toFixed(2)} pp</strong> (t = ${c.t_stat.toFixed(1)})`;
          }
        },
        xAxis: { type: 'value', min: -35, max: 16, axisLabel: { color: p.muted, fontFamily: 'JetBrains Mono, monospace', formatter: '{value}' }, splitLine: { lineStyle: { color: p.grid } } },
        yAxis: { type: 'category', data: items.map(c => shortMap[c.term] || c.label), axisLine: { lineStyle: { color: p.axis } }, axisLabel: { color: p.ink, fontSize: 12.5 } },
        series: [{
          type: 'bar',
          barMaxWidth: 22,
          data: items.map(c => ({
            value: c.coef,
            raw: c,
            itemStyle: { color: c.coef < 0 ? p.gap : p.bev, borderRadius: c.coef < 0 ? [4, 0, 0, 4] : [0, 4, 4, 0] },
            label: {
              show: true,
              position: c.coef < -15 ? 'insideRight' : (c.coef < 0 ? 'left' : 'right'),
              distance: 6,
              color: c.coef < -15 ? '#FFFFFF' : p.ink,
              fontFamily: 'JetBrains Mono, monospace',
              fontSize: 11.5,
              fontWeight: 600,
              formatter: () => `${c.coef >= 0 ? '+' : ''}${c.coef.toFixed(2)}`
            }
          }))
        }]
      }, true);
    } else {
      const rf = DATA.regression_and_rf.random_forest;
      document.getElementById('statLeftTitle').textContent = '随机森林特征重要性';
      pillsEl.innerHTML = `
        <span class="stat-pill">${mathHTML(`R^2_{\\text{CV5}} = ${rf.cv5_r2_mean.toFixed(4)}`)}</span>
        <span class="stat-pill">${mathHTML(`\\mathrm{MAE} = ${rf.cv5_mae_mean.toFixed(2)}\\text{ pp}`)}</span>
      `;
      const items = rf.feature_importance_pct.slice().reverse();
      chart.setOption({
        animationDuration: 360,
        grid: { left: 136, right: 48, top: 16, bottom: 34 },
        tooltip: { ...tip(p), trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: v => `${v}%` },
        xAxis: { type: 'value', axisLabel: { color: p.muted, fontFamily: 'JetBrains Mono, monospace', formatter: '{value}%' }, splitLine: { lineStyle: { color: p.grid } } },
        yAxis: { type: 'category', data: items.map(x => x.feature), axisLine: { lineStyle: { color: p.axis } }, axisLabel: { color: p.ink, fontSize: 12.5 } },
        series: [{
          type: 'bar',
          barMaxWidth: 22,
          data: items.map((x, idx) => ({
            value: x.importance,
            itemStyle: { color: idx === items.length - 1 ? p.ice : (idx === items.length - 2 ? p.bev : p.hev), borderRadius: [0, 4, 4, 0] }
          })),
          label: { show: true, position: 'right', fontFamily: 'JetBrains Mono, monospace', fontSize: 12, color: p.ink, formatter: '{c}%' }
        }]
      }, true);
    }
  }

  function renderHeatmap() {
    const chart = ensureChart('heat', 'heatmapChart');
    const p = pal();
    const hm = DATA.mileage_age_heatmap;
    const raw = (hm[state.heatEnergy] || []).filter(x => x[2] !== null);

    const ramp = state.heatEnergy === 'BEV'
      ? (p.dark ? ['#0D2E35', '#0F766E', '#14B8A6', '#5EEAD4'] : ['#CCFBF1', '#5EEAD4', '#0D9488', '#115E59'])
      : (state.heatEnergy === 'HEV_PHEV'
        ? (p.dark ? ['#22183E', '#5B21B6', '#7C3AED', '#C4B5FD'] : ['#EDE9FE', '#A78BFA', '#6D28D9', '#4C1D95'])
        : (p.dark ? ['#10223E', '#1E40AF', '#3B82F6', '#93C5FD'] : ['#DBEAFE', '#60A5FA', '#1D4ED8', '#1E3A8A']));

    // Dynamic high-contrast cell text based on value & theme!
    const data = raw.map(x => {
      const val = x[2];
      const darkCell = p.dark ? (val < 64) : (val >= 46);
      return {
        value: [x[0], x[1], val, x[3]],
        label: { color: darkCell ? '#FFFFFF' : '#0F172A' }
      };
    });

    chart.setOption({
      animationDuration: 340,
      grid: { left: 76, right: 16, top: 14, bottom: 52 },
      tooltip: {
        ...tip(p),
        formatter: (x) => {
          const [ci, ri, rate, cnt] = x.value;
          return `<strong>${hm.ages[ci]}年 · ${hm.mileage_bins[ri]}</strong><br/>保值率：<strong>${rate}%</strong> (n=${cnt})<br/><span style="opacity:0.75;font-size:11.5px;">点击查看对应实采车源 →</span>`;
        }
      },
      xAxis: { type: 'category', data: hm.ages.map(a => `${a}年`), axisLine: { lineStyle: { color: p.axis } }, axisLabel: { color: p.muted, fontSize: 12.5 } },
      yAxis: { type: 'category', data: hm.mileage_bins, axisLine: { lineStyle: { color: p.axis } }, axisLabel: { color: p.ink, fontSize: 12 } },
      visualMap: {
        min: 20, max: 90, orient: 'horizontal', left: 'center', bottom: 2,
        itemWidth: 12, itemHeight: 150, textStyle: { color: p.muted, fontSize: 11.5 },
        inRange: { color: ramp }
      },
      series: [{
        type: 'heatmap',
        data,
        label: { show: true, formatter: (x) => `${x.value[2]}%`, fontFamily: 'JetBrains Mono, monospace', fontSize: 11, fontWeight: 600 },
        itemStyle: { borderColor: p.dark ? '#0F1A2D' : '#FFFFFF', borderWidth: 2, borderRadius: 4 }
      }]
    }, true);

    chart.off('click');
    chart.on('click', () => {
      // Cross-tab jump: filter Explorer by currently active heatmap powertrain!
      state.sampleEnergy = state.heatEnergy;
      state.samplePage = 1;
      document.querySelectorAll('[data-filter-type]').forEach(b => b.classList.toggle('active', b.getAttribute('data-filter-type') === state.sampleEnergy));
      switchTab('explorer');
    });
  }

  /* ------------------------------------------------------------------------
     TAB 3: Brand Matrix Quadrant + Live Brand-vs-Brand SQLite Comparator
     ------------------------------------------------------------------------ */
  function renderBrandMatrix() {
    const chart = ensureChart('brand', 'brandMatrixChart');
    const p = pal();
    const allB = DATA.brand_matrix;
    const filtered = allB.filter(b => state.brandCamp === 'all' || b.camp === state.brandCamp);

    const rates = allB.map(b => b.rate);
    const stabs = allB.map(b => b.stability);
    const medX = rates.slice().sort((a, b) => a - b)[Math.floor(rates.length / 2)] || 65;
    const medY = stabs.slice().sort((a, b) => a - b)[Math.floor(stabs.length / 2)] || 68;

    const toPts = arr => arr.map(b => ({ name: b.name, value: [b.rate, b.stability, b.count], raw: b }));

    chart.setOption({
      animationDuration: 380,
      grid: { left: 54, right: 24, top: 34, bottom: 44 },
      tooltip: {
        ...tip(p),
        trigger: 'item',
        formatter: (x) => {
          const b = x.data.raw;
          return `<strong>${b.name}</strong><br/>2–4年保值率：<strong>${b.rate.toFixed(1)}%</strong><br/>稳定性指数：<strong>${b.stability}</strong> · 样本 ${b.count} 辆<br/><span style="opacity:0.75;font-size:11.5px;">点击设为右侧对比品牌</span>`;
        }
      },
      xAxis: {
        name: '2–4 年均保值率 (%)', nameLocation: 'middle', nameGap: 26,
        nameTextStyle: { color: p.muted, fontSize: 12 },
        min: Math.max(30, Math.floor(Math.min(...rates) - 6)),
        max: Math.min(100, Math.ceil(Math.max(...rates) + 6)),
        axisLine: { lineStyle: { color: p.axis } },
        axisLabel: { color: p.muted, fontFamily: 'JetBrains Mono, monospace' },
        splitLine: { lineStyle: { color: p.grid } }
      },
      yAxis: {
        name: '稳定性', nameTextStyle: { color: p.muted, fontSize: 12 },
        min: Math.max(35, Math.floor(Math.min(...stabs) - 6)),
        max: Math.min(100, Math.ceil(Math.max(...stabs) + 6)),
        axisLine: { lineStyle: { color: p.axis } },
        axisLabel: { color: p.muted, fontFamily: 'JetBrains Mono, monospace' },
        splitLine: { lineStyle: { color: p.grid } }
      },
      series: [
        {
          name: '传统主力',
          type: 'scatter',
          data: toPts(filtered.filter(b => b.camp === 'ice')),
          symbolSize: v => Math.max(14, Math.min(34, Math.sqrt(v[2]) * 0.85)),
          itemStyle: { color: p.ice, opacity: 0.85, borderColor: p.dark ? '#0F1A2D' : '#FFFFFF', borderWidth: 1.5 },
          label: { show: true, formatter: '{b}', position: 'top', distance: 5, color: p.ink, fontSize: 11.5, fontWeight: 600 },
          labelLayout: { hideOverlap: true },
          markLine: { silent: true, symbol: 'none', lineStyle: { color: p.axis, type: 'dashed' }, label: { show: false }, data: [{ xAxis: medX }, { yAxis: medY }] }
        },
        {
          name: '新能源活跃',
          type: 'scatter',
          data: toPts(filtered.filter(b => b.camp === 'nev')),
          symbol: 'diamond',
          symbolSize: v => Math.max(16, Math.min(36, Math.sqrt(v[2]) * 0.9)),
          itemStyle: { color: p.bev, opacity: 0.88, borderColor: p.dark ? '#0F1A2D' : '#FFFFFF', borderWidth: 1.5 },
          label: { show: true, formatter: '{b}', position: 'top', distance: 5, color: p.ink, fontSize: 11.5, fontWeight: 600 },
          labelLayout: { hideOverlap: true }
        }
      ]
    }, true);

    chart.off('click');
    chart.on('click', (params) => {
      if (params.data && params.data.raw) {
        const clicked = params.data.raw.name;
        if (clicked !== state.brandA) {
          state.brandB = clicked;
          const selB = document.getElementById('brandSelectB');
          if (Array.from(selB.options).some(o => o.value === clicked)) {
            selB.value = clicked;
            loadBrandCompare();
          }
        }
      }
    });
  }

  async function loadBrandCompare() {
    const chart = ensureChart('brandCmp', 'brandCompareChart');
    const p = pal();
    let cmp;
    if (STATIC_MODE) {
      cmp = {
        a: STATIC_BRAND_CURVES[state.brandA] || { name: state.brandA, count: 0, avg_rate: 0, bev_pct: 0, curve: [] },
        b: STATIC_BRAND_CURVES[state.brandB] || { name: state.brandB, count: 0, avg_rate: 0, bev_pct: 0, curve: [] }
      };
    } else {
      const res = await fetch(`/api/brand_compare?a=${encodeURIComponent(state.brandA)}&b=${encodeURIComponent(state.brandB)}`);
      cmp = await res.json();
    }

    document.getElementById('vsNameA').textContent = cmp.a.name;
    document.getElementById('vsRateA').textContent = `${cmp.a.avg_rate.toFixed(1)}%`;
    document.getElementById('vsCntA').textContent = `n=${cmp.a.count} · 纯电${cmp.a.bev_pct}%`;

    document.getElementById('vsNameB').textContent = cmp.b.name;
    document.getElementById('vsRateB').textContent = `${cmp.b.avg_rate.toFixed(1)}%`;
    document.getElementById('vsCntB').textContent = `n=${cmp.b.count} · 纯电${cmp.b.bev_pct}%`;

    chart.setOption({
      animationDuration: 360,
      legend: { top: 0, right: 8, textStyle: { color: p.ink, fontSize: 13 } },
      grid: { left: 50, right: 20, top: 34, bottom: 34 },
      tooltip: { ...tip(p), trigger: 'axis', valueFormatter: v => (v == null ? '样本不足' : `${v}%`) },
      xAxis: { type: 'category', data: ['1年','2年','3年','4年','5年','6年','7年','8年'], boundaryGap: false, axisLine: { lineStyle: { color: p.axis } }, axisLabel: { color: p.muted, fontSize: 12.5 } },
      yAxis: { type: 'value', min: 15, max: 100, interval: 15, axisLabel: { color: p.muted, fontFamily: 'JetBrains Mono, monospace', formatter: '{value}%' }, splitLine: { lineStyle: { color: p.grid } } },
      series: [
        { name: cmp.a.name, type: 'line', data: cmp.a.curve, connectNulls: true, smooth: 0.28, symbolSize: 9, itemStyle: { color: p.ice }, lineStyle: { color: p.ice, width: 3 } },
        { name: cmp.b.name, type: 'line', data: cmp.b.curve, connectNulls: true, smooth: 0.28, symbol: 'diamond', symbolSize: 9, itemStyle: { color: p.bev }, lineStyle: { color: p.bev, width: 3, type: 'dashed' } }
      ]
    }, true);
  }

  /* ------------------------------------------------------------------------
     TAB 4: Interactive TCO Simulator + Crossover Cost Trajectory
     ------------------------------------------------------------------------ */
  function updateSimulator() {
    if (!DATA) return;
    const chart = ensureChart('sim', 'simChart');
    const p = pal();

    const budget = Number(document.getElementById('budgetRange').value);
    const years = Number(document.getElementById('yearsRange').value);
    const annualKm = Number(document.getElementById('mileageRange').value) / 10;
    const scene = ENERGY_SCENES[state.simScene];

    document.getElementById('budgetVal').textContent = `${budget} 万元`;
    document.getElementById('yearsVal').textContent = `${years} 年`;
    document.getElementById('mileageVal').textContent = `${annualKm.toFixed(1)} 万km/年`;
    document.getElementById('sceneCostTag').textContent = scene.label;

    const tierKey = budget < 15 ? 'budget' : (budget <= 30 ? 'mid' : 'luxury');
    const c = DATA.curves_by_tier[tierKey];
    const olsKm = Math.abs((DATA.regression_and_rf.ols.coefficients.find(x => x.term === 'mileage_wan_km') || { coef: -1.84 }).coef);

    const calcForYear = (yr) => {
      const deltaKm = (annualKm - 1.2) * yr;
      const adj = Math.max(-6.0, Math.min(18.0, deltaKm * olsKm * 0.65));
      const rIce = Math.max(15, Math.min(95, c.ICE.means[yr - 1] - adj * 0.92));
      const rHev = Math.max(15, Math.min(95, c.HEV_PHEV.means[yr - 1] - adj * 0.95));
      const rBev = Math.max(12, Math.min(92, c.BEV.means[yr - 1] - adj * 1.10));

      const depIce = budget * (1 - rIce / 100);
      const depHev = budget * (1 - rHev / 100);
      const depBev = budget * (1 - rBev / 100);

      const totKm = annualKm * yr;
      const enIce = totKm * scene.ice;
      const enHev = totKm * scene.hev;
      const enBev = totKm * scene.bev;

      return {
        rIce, rHev, rBev,
        resIce: budget - depIce, resHev: budget - depHev, resBev: budget - depBev,
        depIce, depHev, depBev, enIce, enHev, enBev,
        totIce: depIce + enIce, totHev: depHev + enHev, totBev: depBev + enBev
      };
    };

    const cur = calcForYear(years);
    document.getElementById('simIceRate').textContent = `${cur.rIce.toFixed(1)}%`;
    document.getElementById('simIceResale').textContent = `${cur.resIce.toFixed(2)} 万`;
    document.getElementById('simIceDep').textContent = `${cur.depIce.toFixed(2)} 万`;
    document.getElementById('simIceTotal').textContent = `${cur.totIce.toFixed(2)} 万`;

    document.getElementById('simHevRate').textContent = `${cur.rHev.toFixed(1)}%`;
    document.getElementById('simHevResale').textContent = `${cur.resHev.toFixed(2)} 万`;
    document.getElementById('simHevDep').textContent = `${cur.depHev.toFixed(2)} 万`;
    document.getElementById('simHevTotal').textContent = `${cur.totHev.toFixed(2)} 万`;

    document.getElementById('simBevRate').textContent = `${cur.rBev.toFixed(1)}%`;
    document.getElementById('simBevResale').textContent = `${cur.resBev.toFixed(2)} 万`;
    document.getElementById('simBevDep').textContent = `${cur.depBev.toFixed(2)} 万`;
    document.getElementById('simBevTotal').textContent = `${cur.totBev.toFixed(2)} 万`;

    const bIce = document.getElementById('simBoxIce');
    const bHev = document.getElementById('simBoxHev');
    const bBev = document.getElementById('simBoxBev');
    [bIce, bHev, bBev].forEach(el => el.classList.remove('winner-ice', 'winner-hev', 'winner-bev'));

    const best = Math.min(cur.totIce, cur.totHev, cur.totBev);
    if (best === cur.totHev) {
      bHev.classList.add('winner-hev');
      document.getElementById('simVerdictText').textContent =
        `推荐：混动/插混最优 — 净持有成本 ${cur.totHev.toFixed(2)} 万，比燃油省 ${(cur.totIce - cur.totHev).toFixed(2)} 万，比纯电省 ${(cur.totBev - cur.totHev).toFixed(2)} 万。`;
    } else if (best === cur.totBev) {
      bBev.classList.add('winner-bev');
      document.getElementById('simVerdictText').textContent =
        `推荐：纯电 BEV 最优 — 补能节省覆盖折旧差，净成本 ${cur.totBev.toFixed(2)} 万，比燃油省 ${(cur.totIce - cur.totBev).toFixed(2)} 万。`;
    } else {
      bIce.classList.add('winner-ice');
      document.getElementById('simVerdictText').textContent =
        `推荐：燃油 ICE 最优 — 高残值优势明显，净成本 ${cur.totIce.toFixed(2)} 万，比纯电省 ${(cur.totBev - cur.totIce).toFixed(2)} 万。`;
    }

    if (state.simView === 'trajectory') {
      const yrs = [1, 2, 3, 4, 5, 6, 7, 8];
      const tIce = yrs.map(y => Number(calcForYear(y).totIce.toFixed(2)));
      const tHev = yrs.map(y => Number(calcForYear(y).totHev.toFixed(2)));
      const tBev = yrs.map(y => Number(calcForYear(y).totBev.toFixed(2)));
      chart.setOption({
        animationDuration: 260,
        legend: { top: 0, right: 8, textStyle: { color: p.ink, fontSize: 12.5 } },
        grid: { left: 54, right: 20, top: 34, bottom: 30 },
        tooltip: { ...tip(p), trigger: 'axis', valueFormatter: v => `${v} 万元` },
        xAxis: { type: 'category', data: yrs.map(y => `${y}年`), boundaryGap: false, axisLine: { lineStyle: { color: p.axis } }, axisLabel: { color: p.muted } },
        yAxis: { type: 'value', axisLabel: { color: p.muted, fontFamily: 'JetBrains Mono, monospace', formatter: '{value}万' }, splitLine: { lineStyle: { color: p.grid } } },
        series: [
          { name: '燃油 ICE', type: 'line', data: tIce, smooth: 0.25, symbolSize: 7, itemStyle: { color: p.ice }, lineStyle: { color: p.ice, width: 2.8 }, markLine: { silent: true, symbol: 'none', lineStyle: { color: p.gap, type: 'dashed' }, label: { formatter: `当前 ${years}年`, color: p.gap }, data: [{ xAxis: `${years}年` }] } },
          { name: '混动/插混', type: 'line', data: tHev, smooth: 0.25, symbol: 'diamond', symbolSize: 7, itemStyle: { color: p.hev }, lineStyle: { color: p.hev, width: 2.5, type: 'dotted' } },
          { name: '纯电 BEV', type: 'line', data: tBev, smooth: 0.25, symbol: 'rect', symbolSize: 7, itemStyle: { color: p.bev }, lineStyle: { color: p.bev, width: 2.8, type: 'dashed' } }
        ]
      }, true);
    } else {
      chart.setOption({
        animationDuration: 260,
        legend: { top: 0, right: 8, textStyle: { color: p.ink, fontSize: 12.5 } },
        grid: { left: 84, right: 24, top: 32, bottom: 26 },
        tooltip: { ...tip(p), trigger: 'axis', axisPointer: { type: 'shadow' }, valueFormatter: v => `${Number(v).toFixed(2)} 万元` },
        xAxis: { type: 'value', axisLabel: { color: p.muted, fontFamily: 'JetBrains Mono, monospace', formatter: '{value}万' }, splitLine: { lineStyle: { color: p.grid } } },
        yAxis: { type: 'category', data: ['纯电 BEV', '混动/插混', '燃油 ICE'], axisLine: { lineStyle: { color: p.axis } }, axisLabel: { color: p.ink, fontWeight: 600 } },
        series: [
          { name: '残值折旧', type: 'bar', stack: 'c', barWidth: 24, itemStyle: { color: p.ice }, data: [Number(cur.depBev.toFixed(2)), Number(cur.depHev.toFixed(2)), Number(cur.depIce.toFixed(2))] },
          { name: '补能支出', type: 'bar', stack: 'c', barWidth: 24, itemStyle: { color: p.bev, borderRadius: [0, 5, 5, 0] }, data: [Number(cur.enBev.toFixed(2)), Number(cur.enHev.toFixed(2)), Number(cur.enIce.toFixed(2))] }
        ]
      }, true);
    }
  }

  /* ------------------------------------------------------------------------
     TAB 5: Live SQLite Explorer + Click-Row Detail Modal
     ------------------------------------------------------------------------ */
  async function loadSamples() {
    let payload;
    if (STATIC_MODE) {
      const tierMap = { budget: '经济代步 (<15万)', mid: '中端主流 (15-30万)', luxury: '豪华高端 (30万+)' };
      const q = state.sampleQuery.trim().toLowerCase();
      let rows = STATIC_SAMPLES.filter(r => {
        if (state.sampleEnergy !== 'all' && r.energy_type !== state.sampleEnergy) return false;
        if (state.sampleTier !== 'all' && r.price_tier !== tierMap[state.sampleTier]) return false;
        if (q && !`${r.brand_cn} ${r.model_display} ${r.prefecture || ''}`.toLowerCase().includes(q)) return false;
        return true;
      });
      const mul = state.sampleDir === 'asc' ? 1 : -1;
      rows.sort((a, b) => (Number(a[state.sampleSort]) - Number(b[state.sampleSort])) * mul);
      const pageSize = 12;
      const total = rows.length;
      const totalPages = Math.max(1, Math.ceil(total / pageSize));
      const page = Math.min(state.samplePage, totalPages);
      payload = { total, page, total_pages: totalPages, items: rows.slice((page - 1) * pageSize, page * pageSize) };
    } else {
      const qs = new URLSearchParams({
        energy: state.sampleEnergy,
        tier: state.sampleTier,
        q: state.sampleQuery,
        sort: state.sampleSort,
        dir: state.sampleDir,
        page: String(state.samplePage),
        page_size: '12'
      });
      const res = await fetch(`/api/samples?${qs.toString()}`);
      payload = await res.json();
    }
    LAST_SAMPLES = payload.items;

    document.getElementById('pagerInfo').textContent = `匹配：${payload.total.toLocaleString()} 条（点击任意行查看车源对比详情）`;
    document.getElementById('pageIndicator').textContent = `${payload.page} / ${payload.total_pages}`;
    document.getElementById('prevPageBtn').disabled = payload.page <= 1;
    document.getElementById('nextPageBtn').disabled = payload.page >= payload.total_pages;

    const tbody = document.getElementById('sampleTableBody');
    if (!payload.items.length) {
      tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;padding:28px;color:var(--ink-muted);">无匹配记录</td></tr>`;
      return;
    }

    const clsMap = { ICE: 'ice', HEV_PHEV: 'hev', BEV: 'bev' };
    tbody.innerHTML = payload.items.map((r, idx) => {
      const cls = clsMap[r.energy_type] || 'ice';
      return `
        <tr data-row-idx="${idx}">
          <td><strong>${r.model_display}</strong> <span style="color:var(--ink-muted);font-size:0.8rem;">${r.model_year}款</span></td>
          <td><span class="badge ${cls}">${r.energy_label_cn}</span></td>
          <td class="tabular">${r.car_age_years}年</td>
          <td class="tabular">${Number(r.mileage_wan_km).toFixed(2)}万km</td>
          <td class="tabular">¥${Number(r.msrp_cny_wan).toFixed(1)}万</td>
          <td class="tabular"><strong>¥${Number(r.price_cny_wan).toFixed(1)}万</strong></td>
          <td>
            <div class="rate-bar">
              <div class="rate-track"><div class="rate-fill ${cls}" style="width:${Math.min(100, r.retention_rate_pct)}%"></div></div>
              <strong class="tabular">${Number(r.retention_rate_pct).toFixed(1)}%</strong>
            </div>
          </td>
          <td style="color:var(--ink-secondary);">${r.prefecture || '--'}</td>
        </tr>
      `;
    }).join('');

    tbody.querySelectorAll('tr[data-row-idx]').forEach(tr => {
      tr.addEventListener('click', () => {
        const rec = LAST_SAMPLES[Number(tr.getAttribute('data-row-idx'))];
        openCarModal(rec);
      });
    });
  }

  function openCarModal(r) {
    const peerCurve = DATA.curves_by_tier.all[r.energy_type];
    const peerMean = peerCurve ? peerCurve.means[Math.max(0, Math.min(7, r.car_age_years - 1))] : 60;
    const diff = (r.retention_rate_pct - peerMean).toFixed(1);
    const cls = r.energy_type === 'BEV' ? 'bev' : (r.energy_type === 'HEV_PHEV' ? 'hev' : 'ice');

    document.getElementById('carModalTitle').innerHTML = `${r.model_display} <span class="badge ${cls}">${r.energy_label_cn}</span>`;
    document.getElementById('carModalBody').innerHTML = `
      <div class="detail-grid">
        <div class="detail-kv"><div class="detail-k">实证保值率</div><div class="detail-v">${Number(r.retention_rate_pct).toFixed(1)}%</div></div>
        <div class="detail-kv"><div class="detail-k">相对同车龄均值 (${peerMean.toFixed(1)}%)</div><div class="detail-v" style="color:${Number(diff) >= 0 ? 'var(--bev-color)' : 'var(--gap-color)'}">${Number(diff) >= 0 ? '+' : ''}${diff} pp</div></div>
        <div class="detail-kv"><div class="detail-k">二手挂牌价 (参考折算)</div><div class="detail-v">¥${Number(r.price_cny_wan).toFixed(1)} 万 (${r.base_price_jpy_wan}万JPY)</div></div>
        <div class="detail-kv"><div class="detail-k">官方新车指导价</div><div class="detail-v">¥${Number(r.msrp_cny_wan).toFixed(1)} 万 (${r.msrp_jpy_wan}万JPY)</div></div>
        <div class="detail-kv"><div class="detail-k">年式 / 车龄 / 里程</div><div class="detail-v">${r.model_year}款 · ${r.car_age_years}年 · ${Number(r.mileage_wan_km).toFixed(2)}万km</div></div>
        <div class="detail-kv"><div class="detail-k">地区 / 车源编号</div><div class="detail-v">${r.prefecture || '--'} · ${r.listing_id}</div></div>
      </div>
      <div style="display:flex;justify-content:flex-end;gap:10px;margin-top:8px;">
        <a href="${r.detail_url}" target="_blank" rel="noopener" class="btn btn-primary">查看原始挂牌页面 ↗</a>
      </div>
    `;
    document.getElementById('carModal').classList.add('open');
  }

  /* ------------------------------------------------------------------------
     Theme & Bootstrap
     ------------------------------------------------------------------------ */
  function toggleTheme() {
    state.theme = state.theme === 'light' ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', state.theme);
    const dk = state.theme === 'dark';
    document.getElementById('iconSun').style.display = dk ? 'block' : 'none';
    document.getElementById('iconMoon').style.display = dk ? 'none' : 'block';
    switchTab(state.activeTab);
  }

  function bindSeg(sel, attr, cb) {
    const btns = document.querySelectorAll(sel);
    btns.forEach(b => b.addEventListener('click', () => {
      btns.forEach(x => x.classList.remove('active'));
      b.classList.add('active');
      cb(b.getAttribute(attr));
    }));
  }

  async function init() {
    try {
      const r1 = await fetch('/api/analysis');
      if (!r1.ok) throw new Error('no-flask');
      const r2 = await fetch('/api/brands_list');
      DATA = await r1.json();
      BRANDS_LIST = await r2.json();
    } catch {
      STATIC_MODE = true;
      const [dRes, bRes, sRes] = await Promise.all([
        fetch('./data/analysis_results.json').then(r => r.json()),
        fetch('./data/brands_static.json').then(r => r.json()),
        fetch('./data/samples_static.json').then(r => r.json())
      ]);
      DATA = dRes;
      BRANDS_LIST = bRes.list || [];
      STATIC_BRAND_CURVES = bRes.curves || {};
      STATIC_SAMPLES = sRes || [];
      // Rewrite Flask-only /figures and /api/export URLs for static GitHub Pages hosting
      document.querySelectorAll('a[href^="/figures/"]').forEach(a => a.setAttribute('href', '../..' + a.getAttribute('href')));
      document.querySelectorAll('img[src^="/figures/"]').forEach(img => img.setAttribute('src', '../..' + img.getAttribute('src')));
      document.querySelectorAll('a[href="/api/export/clean.csv"]').forEach(a => a.setAttribute('href', './data/lab_clean_cars.csv'));
    }

    hydrateKPIs();

    // Populate Brand Comparator Dropdowns
    const selA = document.getElementById('brandSelectA');
    const selB = document.getElementById('brandSelectB');
    const optsHtml = BRANDS_LIST.map(b => `<option value="${b.brand_cn}">${b.brand_cn} (${b.cnt}辆)</option>`).join('');
    selA.innerHTML = optsHtml;
    selB.innerHTML = optsHtml;
    if (BRANDS_LIST.length >= 2) {
      state.brandA = BRANDS_LIST[0].brand_cn;
      state.brandB = BRANDS_LIST.find(b => b.brand_cn === '日产' || b.brand_cn === '特斯拉')?.brand_cn || BRANDS_LIST[1].brand_cn;
      selA.value = state.brandA;
      selB.value = state.brandB;
    }

    // Tab buttons
    document.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', () => switchTab(btn.getAttribute('data-tab')));
    });

    // Tab 1 controls
    bindSeg('[data-tier]', 'data-tier', v => { state.tier = v; renderCurveChart(); });
    bindSeg('[data-mode]', 'data-mode', v => { state.curveMode = v; renderCurveChart(); });
    document.getElementById('toggleFitBtn').addEventListener('click', (e) => {
      state.showFit = !state.showFit;
      e.currentTarget.classList.toggle('on', state.showFit);
      renderCurveChart();
    });
    document.getElementById('toggleBandBtn').addEventListener('click', (e) => {
      state.showBand = !state.showBand;
      e.currentTarget.classList.toggle('on', state.showBand);
      renderCurveChart();
    });
    document.querySelectorAll('.yr-pill').forEach(btn => {
      btn.addEventListener('click', () => {
        state.selectedYearIdx = Number(btn.getAttribute('data-yr'));
        updateYearReadout();
      });
    });

    // Tab 2 controls
    bindSeg('[data-stat-view]', 'data-stat-view', v => { state.statView = v; renderStatLeft(); });
    bindSeg('[data-box-year]', 'data-box-year', v => { state.boxYear = v; renderStatLeft(); });
    bindSeg('[data-heat-energy]', 'data-heat-energy', v => { state.heatEnergy = v; renderHeatmap(); });

    // Tab 3 controls
    bindSeg('[data-camp]', 'data-camp', v => { state.brandCamp = v; renderBrandMatrix(); });
    selA.addEventListener('change', e => { state.brandA = e.target.value; loadBrandCompare(); });
    selB.addEventListener('change', e => { state.brandB = e.target.value; loadBrandCompare(); });

    // Tab 4 controls
    bindSeg('[data-energy-scene]', 'data-energy-scene', v => { state.simScene = v; updateSimulator(); });
    bindSeg('[data-sim-view]', 'data-sim-view', v => { state.simView = v; updateSimulator(); });
    ['budgetRange', 'yearsRange', 'mileageRange'].forEach(id => {
      document.getElementById(id).addEventListener('input', updateSimulator);
    });

    // Tab 5 controls
    bindSeg('[data-filter-type]', 'data-filter-type', v => { state.sampleEnergy = v; state.samplePage = 1; loadSamples(); });
    bindSeg('[data-filter-tier]', 'data-filter-tier', v => { state.sampleTier = v; state.samplePage = 1; loadSamples(); });
    document.getElementById('sampleSearch').addEventListener('input', e => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => { state.sampleQuery = e.target.value; state.samplePage = 1; loadSamples(); }, 200);
    });
    document.querySelectorAll('th.sortable').forEach(th => {
      th.addEventListener('click', () => {
        const k = th.getAttribute('data-sort');
        state.sampleDir = (state.sampleSort === k && state.sampleDir === 'desc') ? 'asc' : 'desc';
        state.sampleSort = k;
        state.samplePage = 1;
        loadSamples();
      });
    });
    document.getElementById('prevPageBtn').addEventListener('click', () => { if (state.samplePage > 1) { state.samplePage--; loadSamples(); } });
    document.getElementById('nextPageBtn').addEventListener('click', () => { state.samplePage++; loadSamples(); });

    // Modals & Theme
    document.getElementById('themeToggle').addEventListener('click', toggleTheme);
    const openGal = () => document.getElementById('galleryModal').classList.add('open');
    document.getElementById('openGalleryBtn').addEventListener('click', openGal);
    document.getElementById('openGalleryBtn2').addEventListener('click', openGal);
    document.getElementById('closeGalleryModal').addEventListener('click', () => document.getElementById('galleryModal').classList.remove('open'));
    document.getElementById('closeCarModal').addEventListener('click', () => document.getElementById('carModal').classList.remove('open'));
    ['carModal', 'galleryModal'].forEach(id => {
      document.getElementById(id).addEventListener('click', (e) => {
        if (e.target.id === id) e.currentTarget.classList.remove('open');
      });
    });

    // Initial tab render
    renderCurveChart();

    window.addEventListener('resize', () => {
      Object.values(charts).forEach(c => c && c.resize());
    });
  }

  document.addEventListener('DOMContentLoaded', init);
})();
