"""Self-contained CoinStats-style local portfolio surface; zero external assets or trackers."""

# ruff: noqa: E501 -- inline CSS/HTML/JS keep their native line structure.

STYLE = """
:root,[data-theme="dark"]{
color-scheme:dark;
--bg:#0b0e14;--surface:#12161f;--surface-hover:#171c28;--inset:#080a0f;
--ink:#f2f4f8;--muted:#98a2b3;--subtle:#7f8a9f;
--line:rgba(255,255,255,.08);--line-strong:rgba(255,255,255,.15);
--accent:#ff9332;--accent-ink:#0b0e14;--accent-bg:rgba(255,147,50,.14);--accent-line:rgba(255,147,50,.32);
--good:#16c784;--good-bg:rgba(22,199,132,.14);--good-line:rgba(22,199,132,.32);
--bad:#f04f58;--bad-bg:rgba(240,79,88,.15);--bad-line:rgba(240,79,88,.34);
--warn:#f5a623;--warn-bg:rgba(245,166,35,.13);--warn-line:rgba(245,166,35,.32);
--series:#ff9332;--b-futures:#3b82f6;--b-earn:#16c784;--b-funding:#8b5cf6;--b-other:#ff9332;
--shadow:0 10px 28px rgba(0,0,0,.32);--sel:#ff933255;--scroll:#2c3548;--scroll-hover:#404c66;
}
[data-theme="light"]{
color-scheme:light;
--bg:#f4f6f9;--surface:#ffffff;--surface-hover:#f8fafc;--inset:#eef1f6;
--ink:#111827;--muted:#4b5563;--subtle:#5f6b7d;
--line:rgba(15,23,42,.085);--line-strong:rgba(15,23,42,.16);
--accent:#c94e00;--accent-ink:#ffffff;--accent-bg:rgba(201,78,0,.09);--accent-line:rgba(201,78,0,.28);
--good:#0c7d50;--good-bg:rgba(12,125,80,.09);--good-line:rgba(12,125,80,.26);
--bad:#b4232c;--bad-bg:rgba(180,35,44,.08);--bad-line:rgba(180,35,44,.26);
--warn:#8a5300;--warn-bg:rgba(217,119,6,.09);--warn-line:rgba(217,119,6,.28);
--series:#d45a00;--b-futures:#2563eb;--b-earn:#0c7d50;--b-funding:#7c3aed;--b-other:#d45a00;
--shadow:0 2px 10px rgba(15,23,42,.05);--sel:#ff933244;--scroll:#c2c9d4;--scroll-hover:#9ea8b8;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:24px;-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI","PingFang SC",sans-serif;transition:background 180ms cubic-bezier(.23,1,.32,1),color 180ms cubic-bezier(.23,1,.32,1)}
::selection{background:var(--sel);color:var(--ink)}
button,input,select{font:inherit;color:inherit}button,select{cursor:pointer}button:disabled{cursor:not-allowed;opacity:.65}
a{color:inherit;text-decoration:none}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
::-webkit-scrollbar{width:7px;height:7px}::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:var(--scroll);border-radius:6px}::-webkit-scrollbar-thumb:hover{background:var(--scroll-hover)}
.num,.money,td,.amount,.tabular{font-variant-numeric:tabular-nums}
.shell{max-width:1480px;margin:0 auto;padding:18px 24px 48px}

/* Header & Action Bar */
.topbar{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;padding-bottom:16px;border-bottom:1px solid var(--line)}
.brand-group{display:flex;align-items:center;gap:12px;min-width:0;flex-wrap:wrap}
.brand{display:inline-flex;align-items:center;gap:10px;font-size:18px;font-weight:750;letter-spacing:-.025em}
.brand-mark{width:32px;height:32px;border-radius:9px;background:var(--accent);color:var(--accent-ink);display:grid;place-items:center;flex-shrink:0}
.brand-mark svg{width:19px;height:19px}
.sync-pill{display:inline-flex;align-items:center;gap:7px;padding:4px 10px;border-radius:999px;background:var(--surface);border:1px solid var(--line);font-size:12px;color:var(--muted)}
.sync-dot{width:7px;height:7px;border-radius:50%;background:var(--good);flex-shrink:0}
.sync-dot.warn{background:var(--warn)}.sync-dot.bad{background:var(--bad)}
.topbar-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.btn{height:34px;padding:0 12px;border-radius:8px;border:1px solid var(--line-strong);background:var(--surface);color:var(--ink);font-size:12px;font-weight:600;display:inline-flex;align-items:center;gap:6px;white-space:nowrap;transition:background 140ms ease,border-color 140ms ease,transform 110ms cubic-bezier(.23,1,.32,1)}
.btn:hover:not(:disabled){background:var(--surface-hover)}.btn:active:not(:disabled){transform:scale(.97)}
.btn svg{width:15px;height:15px;flex-shrink:0}
.btn-primary{background:var(--accent);color:var(--accent-ink);border-color:transparent}
.btn-primary:hover:not(:disabled){background:var(--accent);opacity:.92}
.btn-icon{padding:0 10px}
.boundary-drawer{position:relative}
.boundary-drawer>summary{list-style:none;cursor:pointer}.boundary-drawer>summary::-webkit-details-marker{display:none}
.boundary-popover{position:absolute;right:0;top:40px;z-index:40;width:min(420px,90vw);padding:14px 16px;background:var(--surface);border:1px solid var(--line-strong);border-radius:10px;box-shadow:var(--shadow);font-size:12px;line-height:1.6;color:var(--muted)}
.boundary-popover strong{display:block;color:var(--ink);margin-bottom:6px;font-size:13px}
.refresh-banner{margin-top:12px;padding:10px 14px;border-radius:9px;border:1px solid var(--bad-line);background:var(--bad-bg);color:var(--bad);font-size:12px;display:flex;align-items:center;gap:8px}
.refresh-banner svg{width:16px;height:16px;flex-shrink:0}

/* Sub-nav Tabs & 24h Top Movers */
.subnav{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:16px 0;flex-wrap:wrap}
.view-tabs{display:inline-flex;background:var(--inset);padding:3px;border-radius:10px;border:1px solid var(--line);gap:2px;flex-wrap:nowrap;overflow-x:auto;max-width:100%}
.view-tab{border:0;background:transparent;color:var(--muted);font-size:12px;font-weight:600;padding:6px 13px;border-radius:7px;display:inline-flex;align-items:center;gap:6px;white-space:nowrap;flex-shrink:0;transition:background 140ms ease,color 140ms ease}
.view-tab:hover{color:var(--ink)}.view-tab svg{width:14px;height:14px}
.view-tab.active{background:var(--surface);color:var(--ink);box-shadow:0 1px 3px rgba(0,0,0,.18)}
.movers{display:flex;align-items:center;gap:8px;font-size:12px;color:var(--muted);flex-wrap:wrap}
.mover-chip{display:inline-flex;align-items:center;gap:5px;padding:3px 9px;border-radius:6px;background:var(--surface);border:1px solid var(--line);font-size:12px;font-weight:600;color:var(--ink)}
.up{color:var(--good)}.down{color:var(--bad)}

/* Hero Overview: Net Worth Area Chart + 3D Allocation Donut */
.overview-grid{display:grid;grid-template-columns:minmax(0,1.58fr) minmax(320px,1fr);gap:14px}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:18px 20px;min-width:0}
.panel-head{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;flex-wrap:wrap}
h1{font-size:18px;font-weight:700;letter-spacing:-.02em;margin:0}
h2{font-size:15px;font-weight:700;letter-spacing:-.015em;margin:0;color:var(--ink)}
.hero-title-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.pill{font-size:11px;font-weight:600;line-height:1.4;padding:3px 9px;border-radius:999px;background:var(--inset);border:1px solid var(--line);color:var(--muted);white-space:nowrap}
.money{font-size:38px;font-weight:760;line-height:1.14;letter-spacing:-.03em;margin:10px 0 4px;overflow-wrap:anywhere}
.currency{font-size:14px;font-weight:600;color:var(--muted);letter-spacing:0;margin-left:6px}
.delta-row{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:6px;font-size:12px}
.delta-badge{display:inline-flex;align-items:center;gap:4px;padding:2px 8px;border-radius:6px;font-weight:650;font-size:12px;background:var(--inset);color:var(--muted);border:1px solid var(--line)}
.delta-badge.up{background:var(--good-bg);color:var(--good);border-color:var(--good-line)}
.delta-badge.down{background:var(--bad-bg);color:var(--bad);border-color:var(--bad-line)}
.hero-caption{font-size:12px;color:var(--muted);margin:0}
.secondary-money{font-size:12px;color:var(--muted);margin:8px 0 0}
.secondary-money .currency{font-size:12px;margin-left:0;font-weight:500}
.seg-control{display:inline-flex;background:var(--inset);border:1px solid var(--line);border-radius:8px;padding:2px;gap:2px}
.seg-btn{border:0;background:transparent;color:var(--muted);font-size:11px;font-weight:650;padding:4px 9px;border-radius:6px;transition:background 130ms ease,color 130ms ease}
.seg-btn:hover{color:var(--ink)}.seg-btn.active{background:var(--accent-bg);color:var(--accent)}

/* Net Worth SVG Chart */
.nw-wrap{position:relative;margin-top:12px}
.nw-svg{width:100%;height:146px;display:block;overflow:visible;touch-action:none;cursor:crosshair}
.nw-grid{stroke:var(--line);stroke-width:1;stroke-dasharray:3 3}
.nw-area{fill:url(#nwAreaGrad)}
.nw-line{fill:none;stroke:var(--series);stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round;vector-effect:non-scaling-stroke}
.nw-line-partial{fill:none;stroke:var(--series);stroke-width:2;stroke-dasharray:5 4;stroke-linecap:round;stroke-linejoin:round;opacity:.85;vector-effect:non-scaling-stroke}
.nw-crosshair{stroke:var(--line-strong);stroke-width:1;stroke-dasharray:2 2}
.nw-dot{fill:var(--series);stroke:var(--surface);stroke-width:2}
.nw-readout{position:absolute;top:0;right:0;pointer-events:none;background:var(--surface-hover);border:1px solid var(--line-strong);border-radius:7px;padding:5px 9px;font-size:11px;color:var(--ink);box-shadow:var(--shadow);white-space:nowrap}
.nw-readout span{color:var(--muted);margin-right:6px}
.nw-meta{display:flex;justify-content:space-between;align-items:center;gap:10px;font-size:11px;color:var(--muted);margin-top:6px;flex-wrap:wrap}
.nw-empty{height:120px;display:grid;place-items:center;border:1px dashed var(--line-strong);border-radius:9px;color:var(--muted);font-size:12px;margin-top:12px;padding:12px;text-align:center}
.stats-strip{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:1px solid var(--line);margin-top:14px;padding-top:12px;gap:12px}
.stats-strip dt{font-size:11px;color:var(--muted);font-weight:550}
.stats-strip dd{margin:2px 0 0;font-size:17px;font-weight:700;line-height:1.3}

/* Donut Allocation Panel */
.donut-layout{display:grid;grid-template-columns:138px minmax(0,1fr);align-items:center;gap:16px;margin-top:14px}
.donut-svg{width:138px;height:138px;display:block;flex-shrink:0}
.donut-arc{cursor:pointer;transition:opacity 140ms ease,stroke-width 140ms ease}
.donut-arc.dim{opacity:.32}.donut-arc.hi{stroke-width:19}
.donut-center-val{font-size:14px;font-weight:720;fill:var(--ink);text-anchor:middle}
.donut-center-lbl{font-size:10px;font-weight:550;fill:var(--muted);text-anchor:middle}
.donut-legend{display:grid;gap:7px;min-width:0}
.legend-row{display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px;padding:3px 6px;border-radius:6px;cursor:pointer;transition:background 120ms ease}
.legend-row:hover,.legend-row.hi{background:var(--surface-hover)}
.legend-name{display:flex;align-items:center;gap:7px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:550}
.swatch{width:8px;height:8px;border-radius:2px;flex-shrink:0}
.legend-val{color:var(--muted);font-weight:600;white-space:nowrap}
.alloc-note{font-size:11px;color:var(--muted);margin:12px 0 0;line-height:1.5}
.chart-data{margin-top:10px;font-size:11px;color:var(--muted)}.chart-data summary{cursor:pointer;font-weight:550}
.chart-data table{margin-top:8px;font-size:11px}.chart-data th,.chart-data td{padding:6px 8px}

/* Notice (when unreadable reports exist) */
.status-warn{margin-top:12px;padding:9px 13px;border-radius:9px;border:1px solid var(--warn-line);background:var(--warn-bg);color:var(--warn);font-size:12px}

/* Exchange Cards Strip */
.section{margin-top:18px}
.section-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 10px;flex-wrap:wrap}
.section-head .muted{font-size:12px;color:var(--muted)}
.filter-banner{display:inline-flex;align-items:center;gap:6px;font-size:11px;font-weight:600;color:var(--accent);background:var(--accent-bg);border:1px solid var(--accent-line);border-radius:999px;padding:3px 10px}
.filter-banner button{border:0;background:transparent;color:inherit;font-weight:700;padding:0 2px}
.account-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
.account-grid.cols-6{grid-template-columns:repeat(3,minmax(0,1fr))}
.account-card{background:var(--surface);border:1px solid var(--line);border-radius:11px;padding:13px 14px;min-width:0;display:flex;flex-direction:column;cursor:pointer;transition:background 140ms ease,border-color 140ms ease,transform 120ms cubic-bezier(.23,1,.32,1)}
.account-card:hover{background:var(--surface-hover);border-color:var(--line-strong)}
.account-card.selected{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}
.account-top{display:flex;align-items:center;justify-content:space-between;gap:6px}
.account-brand{display:flex;gap:8px;align-items:center;font-weight:650;font-size:13px;min-width:0}
.exchange-icon{width:24px;height:24px;border-radius:6px;display:grid;place-items:center;font-size:10px;font-weight:800;flex-shrink:0;background:var(--inset);color:var(--ink);border:1px solid var(--line)}
.exchange-icon.ex-bn{background:#f3ba2f;color:#111;border-color:transparent}
.exchange-icon.ex-bg{background:#00d2ff;color:#0b0e14;border-color:transparent}
.exchange-icon.ex-by{background:#f7a600;color:#111;border-color:transparent}
.exchange-icon.ex-gt{background:#2354e6;color:#fff;border-color:transparent}
.exchange-icon.ex-ib{background:#b91c1c;color:#fff;border-color:transparent}
.broker-strip{margin-top:10px;padding:8px 11px;border-radius:8px;background:var(--inset);border:1px solid var(--line);font-size:12px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.broker-strip b{color:var(--ink);font-weight:680}.broker-strip .muted{font-size:11px;color:var(--muted)}
.expired-banner{margin-top:12px;padding:10px 14px;border-radius:9px;border:1px solid var(--warn-line);background:var(--warn-bg);color:var(--warn);font-size:12px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.expired-banner svg{width:16px;height:16px;flex-shrink:0}.expired-banner>div{flex:1;min-width:200px}
.fx-caption{font-size:11px;color:var(--muted);margin:6px 0 0}
.seg-btn:disabled{opacity:.42;cursor:not-allowed}
.hero-controls{display:flex;flex-direction:column;align-items:flex-end;gap:6px}
dialog.manual-modal{border:1px solid var(--line-strong);border-radius:14px;background:var(--surface);color:var(--ink);padding:0;width:min(620px,94vw);box-shadow:var(--shadow)}
dialog.manual-modal::backdrop{background:rgba(0,0,0,.62)}
.modal-head{padding:15px 18px;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:10px}
.modal-head h2{margin:0;font-size:15px}
.modal-body{padding:16px 18px;display:grid;gap:14px;max-height:76vh;overflow-y:auto}
.modal-list{display:grid;gap:8px}
.manual-item{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:9px 11px;border-radius:9px;background:var(--inset);border:1px solid var(--line);font-size:12px;flex-wrap:wrap}
.manual-item.expired{border-color:var(--warn-line);background:var(--warn-bg)}
.manual-meta{display:flex;flex-direction:column;gap:2px;min-width:0}
.manual-meta small{color:var(--muted);font-size:11px}
.manual-form{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding-top:10px;border-top:1px solid var(--line);align-items:start}
.manual-form label{display:grid;gap:4px;font-size:11.5px;color:var(--muted);font-weight:600}
.manual-form input,.manual-form select{height:34px;border-radius:8px;border:1px solid var(--line-strong);background:var(--inset);color:var(--ink);padding:0 10px;font-size:12.5px}
.manual-form .full{grid-column:1 / -1}
.preset-row{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:2px}
.preset-chip{border:1px solid var(--line-strong);background:var(--surface);color:var(--ink);border-radius:6px;padding:2px 8px;font-size:11px;font-weight:600}
.preset-chip:hover{background:var(--surface-hover);border-color:var(--accent)}
.modal-foot{padding:12px 18px;border-top:1px solid var(--line);display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
.modal-msg{font-size:11.5px;color:var(--muted)}.modal-msg.err{color:var(--bad)}
@media(max-width:640px){.manual-form{grid-template-columns:1fr}.hero-controls{align-items:flex-start}}
.acct-share{font-size:11px;font-weight:650;color:var(--muted)}
.account-card .amount{font-size:19px;font-weight:720;letter-spacing:-.02em;margin:9px 0 2px;overflow-wrap:anywhere;line-height:1.25}
.account-card .unit{font-size:11px;color:var(--muted)}
.seg-bar{display:flex;height:5px;border-radius:3px;overflow:hidden;gap:2px;margin:8px 0 4px;background:var(--inset)}
.seg-bar span{display:block;height:100%}
.account-caption{font-size:11px;line-height:1.45;color:var(--muted);min-height:30px;margin:4px 0}
.card-categories{font-size:11px;color:var(--muted);margin-top:2px}.card-categories summary{cursor:pointer;font-weight:600;color:var(--ink);opacity:.86}
.card-breakdown{margin-top:6px;display:grid;gap:3px;font-size:11px;line-height:1.45;padding:6px 8px;background:var(--inset);border-radius:6px}
.card-breakdown div{display:flex;justify-content:space-between;gap:8px}
.state{font-size:11px;color:var(--muted);display:flex;align-items:center;gap:5px;margin-top:auto;padding-top:8px}
.state svg{width:13px;height:13px;flex-shrink:0}
.state.good{color:var(--good)}.state.warn{color:var(--warn)}.state.bad{color:var(--bad)}
.account-card time{font-size:10.5px;color:var(--subtle);display:block;margin-top:3px}

/* Tables */
.table-panel{background:var(--surface);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.table-toolbar{padding:14px 18px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap}
.toolbar-title{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.risk-strip{display:flex;align-items:center;gap:12px;font-size:12px;color:var(--muted);flex-wrap:wrap}
.risk-strip b{color:var(--ink);font-weight:680}.risk-strip b.up{color:var(--good)}.risk-strip b.down{color:var(--bad)}
.filters{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.filters select,.filters input[type="search"]{border:1px solid var(--line-strong);border-radius:8px;background:var(--inset);padding:5px 10px;max-width:190px;color:var(--ink);height:32px;font-size:12px;caret-color:var(--accent)}
.filters input[type="search"]::placeholder{color:var(--muted)}
.toggle{display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--muted);cursor:pointer;padding:0 10px;border:1px solid var(--line);border-radius:8px;background:var(--inset);height:32px;user-select:none;white-space:nowrap}
.toggle:hover{color:var(--ink);border-color:var(--line-strong)}
.toggle input{accent-color:var(--accent);margin:0}
.table-scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:12px;white-space:nowrap}
th{text-align:left;padding:10px 16px;background:var(--inset);color:var(--muted);font-weight:600;font-size:11px;border-bottom:1px solid var(--line)}
td{padding:11px 16px;border-bottom:1px solid var(--line);vertical-align:middle}
th.num,td.num{text-align:right}
tbody tr:last-child td{border-bottom:0}
tbody tr.click-row{cursor:pointer;transition:background 110ms ease}
tbody tr.click-row:hover{background:var(--surface-hover)}
tbody tr.expanded{background:var(--surface-hover)}
.drawer-row td{background:var(--inset);padding:11px 16px 12px 48px;white-space:normal;font-size:11.5px;color:var(--muted);line-height:1.55}
.drawer-grid{display:grid;gap:8px}
.drawer-parts{display:flex;flex-wrap:wrap;gap:8px}
.drawer-part{padding:5px 9px;border-radius:6px;background:var(--surface);border:1px solid var(--line);color:var(--ink);font-size:11px;display:inline-flex;gap:8px;align-items:center}
.drawer-part small{color:var(--muted);font-size:10.5px}
.drawer-prov{font-size:11px;color:var(--muted)}
.drawer-prov code{color:var(--ink);background:var(--surface);padding:1px 5px;border-radius:4px;border:1px solid var(--line)}
.sort{border:0;background:transparent;color:inherit;padding:0;font:inherit;display:inline-flex;align-items:center;gap:4px}
.sort:hover{color:var(--ink)}.sort svg{width:12px;height:12px;opacity:.75}
th[aria-sort="ascending"] .sort,th[aria-sort="descending"] .sort{color:var(--accent)}
th[aria-sort="ascending"] .sort svg,th[aria-sort="descending"] .sort svg{opacity:1}

/* Coin Badges & Pills */
.coin{display:flex;align-items:center;gap:10px;font-weight:680;color:var(--ink)}
.coin-mark{width:28px;height:28px;border-radius:50%;display:grid;place-items:center;font-size:9px;font-weight:800;letter-spacing:-.02em;flex-shrink:0;background:#2e384b;color:#f2f4f8}
.tok-btc{background:#f7931a;color:#111}.tok-eth{background:#627eea;color:#fff}
.tok-bnb{background:#f3ba2f;color:#111}.tok-sol{background:#14b8a6;color:#0b0e14}
.tok-stable{background:#1f9d78;color:#fff}.tok-stake{background:#0284c7;color:#fff}
.tok-equity{background:#7c3aed;color:#fff}.tok-option{background:#d97706;color:#fff}
.tok-platform{background:#3b82f6;color:#fff}.tok-ld{background:#3b4458;color:#cbd5e1}
.coin-text{display:flex;flex-direction:column;min-width:0}
.coin-line{display:flex;align-items:center;gap:6px}
.cat-tag{font-size:10px;font-weight:600;padding:1px 6px;border-radius:4px;background:var(--inset);color:var(--muted);border:1px solid var(--line)}
.scope{font-size:11px;color:var(--muted);display:block;max-width:260px;overflow:hidden;text-overflow:ellipsis;font-weight:450;margin-top:1px}
.chg-pill{display:inline-block;padding:2px 7px;border-radius:5px;font-size:11px;font-weight:650}
.chg-pill.up{background:var(--good-bg);color:var(--good)}.chg-pill.down{background:var(--bad-bg);color:var(--bad)}
.chg-pill.flat{background:var(--inset);color:var(--muted)}
.weight-cell{display:inline-flex;align-items:center;gap:8px;justify-content:flex-end}
.w-track{width:50px;height:5px;border-radius:3px;background:var(--inset);overflow:hidden;display:inline-block}
.w-fill{display:block;height:100%;background:var(--accent);border-radius:3px}
.chev{width:13px;height:13px;color:var(--muted);transition:transform 140ms ease;flex-shrink:0}
tr.expanded .chev{transform:rotate(90deg);color:var(--accent)}

/* Derivatives Badges & Liq Safety Bar */
.side-badge{display:inline-flex;align-items:center;gap:5px;padding:2px 8px;border-radius:6px;font-size:11px;font-weight:680}
.side-badge.long{background:var(--good-bg);color:var(--good);border:1px solid var(--good-line)}
.side-badge.short{background:var(--bad-bg);color:var(--bad);border:1px solid var(--bad-line)}
.side-badge.hedge{background:var(--accent-bg);color:var(--accent);border:1px solid var(--accent-line)}
.side-badge.net{background:var(--inset);color:var(--muted);border:1px solid var(--line)}
.pnl-pos{color:var(--good);font-weight:680}.pnl-neg{color:var(--bad);font-weight:680}
.sub-num{display:block;font-size:11px;color:var(--muted);margin-top:2px;font-weight:450}
.liq-cell{display:inline-flex;align-items:center;gap:6px;justify-content:flex-end}
.liq-track{width:56px;height:5px;border-radius:3px;background:var(--inset);overflow:hidden;display:inline-block}
.liq-fill{display:block;height:100%;border-radius:3px}
.liq-fill.safe{background:var(--good)}.liq-fill.caution{background:var(--warn)}.liq-fill.danger{background:var(--bad)}
.table-footer{border-top:1px solid var(--line);padding:10px 18px;color:var(--muted);font-size:11px;line-height:1.5}
.empty{padding:28px 18px;text-align:center;color:var(--muted);font-size:12px}

/* Diagnostics */
.diagnostics{border:1px solid var(--line);background:var(--surface);border-radius:12px;padding:15px 18px}
.diagnostics>summary{cursor:pointer;font-weight:680;font-size:14px}.diagnostics>div{padding-top:12px}
.detail-row{border-top:1px solid var(--line);padding:11px 0}
.detail-row>summary{display:flex;justify-content:space-between;gap:12px;cursor:pointer;align-items:center}
.inside{padding:8px 0 2px;font-size:12px;color:var(--muted)}
dt{font-weight:600;margin-top:7px;color:var(--ink)}dd{margin:0;overflow-wrap:anywhere}code{font-size:11px}
.bottom-note{margin-top:20px;font-size:11px;color:var(--muted);display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.privacy-on .maskable,.privacy-on .maskable-host{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.08em}
[hidden]{display:none!important}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}*,*::before,*::after{transition:none!important}}
@media(max-width:1180px){.account-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
@media(max-width:920px){.overview-grid{grid-template-columns:1fr}.money{font-size:34px}}
@media(max-width:640px){
.shell{padding:12px 12px 36px}.topbar{gap:10px}.brand{font-size:16px}
.account-grid,.account-grid.cols-6{grid-template-columns:repeat(2,minmax(0,1fr))}.money{font-size:32px}
.donut-layout{grid-template-columns:116px minmax(0,1fr);gap:12px}.donut-svg{width:116px;height:116px}
.table-toolbar{align-items:flex-start;flex-direction:column;padding:12px 14px}
.filters{width:100%}.filters select,.filters input[type="search"]{flex:1;min-width:120px;max-width:none}
th,td{padding:9px 12px}.drawer-row td{padding:10px 12px 11px 22px}
.detail-row>summary{flex-wrap:wrap}.stats-strip dd{font-size:15px}
.boundary-popover{left:0;right:auto}}
"""

SCRIPT = r"""
const ROOT=document.documentElement;
const MAIN=document.querySelector('#portfolio-main');
const SCALE=1000000000000000000n;
const ZERO_TOL=0n;
function safeGet(k){try{return localStorage.getItem(k);}catch(_){return null;}}
function safeSet(k,v){try{localStorage.setItem(k,v);}catch(_){}}

/* Theme & Privacy */
const themeBtn=document.querySelector('#theme-toggle');
const themeIconSun=document.querySelector('#icon-sun');
const themeIconMoon=document.querySelector('#icon-moon');
const themeLabel=document.querySelector('#theme-label');
function applyTheme(t){
ROOT.dataset.theme=t;
if(themeIconSun)themeIconSun.hidden=t!=='dark';
if(themeIconMoon)themeIconMoon.hidden=t==='dark';
if(themeLabel)themeLabel.textContent=t==='dark'?'亮色':'暗色';
if(themeBtn)themeBtn.setAttribute('aria-pressed',t==='light'?'true':'false');}
const savedTheme=safeGet('ed_theme');
applyTheme(savedTheme==='light'||savedTheme==='dark'?savedTheme:'dark');
if(themeBtn)themeBtn.addEventListener('click',()=>{
const next=ROOT.dataset.theme==='dark'?'light':'dark';applyTheme(next);safeSet('ed_theme',next);});

let masked=safeGet('ed_privacy')==='1';
const privBtn=document.querySelector('#privacy-toggle');
const iconEye=document.querySelector('#icon-eye');
const iconEyeOff=document.querySelector('#icon-eye-off');
const privLabel=document.querySelector('#privacy-label');
function applyPrivacy(){
document.body.classList.toggle('privacy-on',masked);
if(iconEye)iconEye.hidden=masked;
if(iconEyeOff)iconEyeOff.hidden=!masked;
if(privLabel)privLabel.textContent=masked?'显示金额':'隐藏金额';
if(privBtn)privBtn.setAttribute('aria-pressed',masked?'true':'false');
document.querySelectorAll('.maskable').forEach(el=>{
if(el.dataset.raw===undefined)el.dataset.raw=el.textContent;
el.textContent=masked?'••••••':el.dataset.raw;});
document.querySelectorAll('.maskable-host').forEach(el=>{
const tn=Array.from(el.childNodes).find(n=>n.nodeType===3);if(!tn)return;
if(el.dataset.raw===undefined)el.dataset.raw=tn.nodeValue;
tn.nodeValue=masked?'••••••':el.dataset.raw;});}
if(privBtn)privBtn.addEventListener('click',()=>{
masked=!masked;safeSet('ed_privacy',masked?'1':'0');applyPrivacy();renderHeroCurrency();renderChart();renderDonut();});

/* BigInt exact decimal helpers */
function expandSci(s){const m=String(s).match(/^(\d+)(?:\.(\d+))?[eE]([+-]?\d+)$/);if(!m)return String(s);
const digits=m[1]+(m[2]||'');const exp=parseInt(m[3],10)-(m[2]?m[2].length:0);
if(exp>=0)return digits+'0'.repeat(exp);
const pos=digits.length+exp;return pos>0?digits.slice(0,pos)+'.'+digits.slice(pos):'0.'+'0'.repeat(-pos)+digits;}
function toBig(s){if(s===undefined||s===null||s==='')return null;
const str=String(s).trim();if(!str)return null;
const neg=str.startsWith('-');const clean=neg?str.slice(1):(str.startsWith('+')?str.slice(1):str);
const raw=expandSci(clean);if(!/^\d+(?:\.\d+)?$/.test(raw))return null;
const parts=raw.split('.');const whole=BigInt(parts[0]||'0')*SCALE;
const fracStr=((parts[1]||'')+'000000000000000000').slice(0,18);
const val=whole+BigInt(fracStr);return neg?-val:val;}
function addCommas(intStr){return intStr.replace(/\B(?=(\d{3})+(?!\d))/g,',');}
function rawDec(big){const neg=big<0n;const v=neg?-big:big;
return (neg?'-':'')+(v/SCALE).toString()+'.'+(v%SCALE).toString().padStart(18,'0');}
function fmtQty(big){if(big===0n)return '0';const neg=big<0n;const v=neg?-big:big;const w=(v/SCALE).toString();
const f=(v%SCALE).toString().padStart(18,'0').slice(0,8).replace(/0+$/,'');
if(w==='0'&&!f)return neg?'<-0.00000001':'<0.00000001';
return (neg?'-':'')+addCommas(w)+(f?'.'+f:'');}
function fmtMoney(big){const neg=big<0n;const v=neg?-big:big;
const cents=(v+5000000000000000n)/10000000000000000n;
const w=(cents/100n).toString();const f=(cents%100n).toString().padStart(2,'0');
return (neg?'-':'')+addCommas(w)+'.'+f;}
function fmtPriceBig(big){if(big===null)return '—';const neg=big<0n;const v=neg?-big:big;
const absInt=v/SCALE;
if(absInt>=1000n)return (neg?'-':'')+fmtMoney(v);
const d=absInt>=1n?4:(v>=SCALE/100n?4:(v>=SCALE/10000n?6:8));
const w=absInt.toString();const f=(v%SCALE).toString().padStart(18,'0').slice(0,d).replace(/0+$/,'');
return (neg?'-':'')+addCommas(w)+(f?'.'+f:'');}
function makeEl(tag,cls,text){const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el;}
function maskSpan(raw){const sp=makeEl('span','maskable',masked?'••••••':raw);sp.dataset.raw=raw;return sp;}

/* View Tabs */
const viewSecs={hero:document.querySelector('#overview'),accounts:document.querySelector('#accounts'),
positions:document.querySelector('#positions'),holdings:document.querySelector('#holdings'),
diagnostics:document.querySelector('#diagnostics')};
document.querySelectorAll('#view-tabs .view-tab').forEach(tab=>{tab.addEventListener('click',()=>{
document.querySelectorAll('#view-tabs .view-tab').forEach(t=>t.classList.remove('active'));tab.classList.add('active');
const v=tab.dataset.view;
if(viewSecs.hero)viewSecs.hero.hidden=v!=='all';
if(viewSecs.accounts)viewSecs.accounts.hidden=v==='diagnostics';
if(viewSecs.positions)viewSecs.positions.hidden=!(v==='all'||v==='positions');
if(viewSecs.holdings)viewSecs.holdings.hidden=!(v==='all'||v==='holdings');
if(viewSecs.diagnostics){viewSecs.diagnostics.hidden=!(v==='all'||v==='diagnostics');
if(v==='diagnostics'){const d=viewSecs.diagnostics.querySelector('details');if(d)d.open=true;}}});});

/* Parse embedded JSON payloads safely */
let historyData=null;
let allocData=null;
let fxData=null;
try{if(MAIN&&MAIN.dataset.history)historyData=JSON.parse(MAIN.dataset.history);}catch(_){}
try{if(MAIN&&MAIN.dataset.alloc)allocData=JSON.parse(MAIN.dataset.alloc);}catch(_){}
try{if(MAIN&&MAIN.dataset.fx)fxData=JSON.parse(MAIN.dataset.fx);}catch(_){}
const portfolioTotalBig=MAIN&&MAIN.dataset.totalUsdt?toBig(MAIN.dataset.totalUsdt):null;
const dustThresholdBig=MAIN&&MAIN.dataset.dustThreshold?toBig(MAIN.dataset.dustThreshold):SCALE;

/* Multi-Currency Display Switcher (native / usd / jpy) */
let activeCcy='native';
const heroValEl=document.querySelector('#portfolio-value');
const fxCapEl=document.querySelector('#fx-caption');
const heroNativeRaw=heroValEl?Array.from(heroValEl.childNodes).find(n=>n.nodeType===3)?.nodeValue||'':'';
const heroNativeUnit=heroValEl?.querySelector('.currency')?.textContent||'';
function renderHeroCurrency(){
if(!heroValEl)return;
const tn=Array.from(heroValEl.childNodes).find(n=>n.nodeType===3);
const unitEl=heroValEl.querySelector('.currency');
if(activeCcy==='native'||!fxData||!fxData.available){
if(tn){tn.nodeValue=masked?'••••••':heroNativeRaw;heroValEl.dataset.raw=heroNativeRaw;}
if(unitEl)unitEl.textContent=heroNativeUnit;
if(fxCapEl)fxCapEl.hidden=true;
return;}
const usdtUsd=toBig(fxData.usdt_usd)||0n;
const usdJpy=toBig(fxData.usd_jpy)||0n;
const cUsdt=toBig(fxData.crypto_usdt)||0n;
let totalUsd=(cUsdt*usdtUsd)/SCALE;
totalUsd+=toBig(fxData.crypto_usd_anchor)||0n;
const bTotals=fxData.broker_totals||{};
Object.keys(bTotals).forEach(ccy=>{
const val=toBig(bTotals[ccy])||0n;
if(ccy==='USD')totalUsd+=val;
else if(ccy==='JPY'&&usdJpy>0n)totalUsd+=(val*SCALE)/usdJpy;
else if(fxData.rates&&fxData.rates['USD'+ccy]){
const r=toBig(fxData.rates['USD'+ccy]);if(r&&r>0n)totalUsd+=(val*SCALE)/r;}});
let disp='',unit='';
if(activeCcy==='usd'){disp='≈ $'+fmtMoney(totalUsd);unit='USD（含加密+证券参考折合）';}
else{const totalJpy=(totalUsd*usdJpy)/SCALE;
const w=(totalJpy+SCALE/2n)/SCALE;disp='≈ ¥'+addCommas(w.toString());unit='JPY（含加密+证券参考折合）';}
if(tn){tn.nodeValue=masked?'••••••':disp;heroValEl.dataset.raw=disp;}
if(unitEl)unitEl.textContent=unit;
if(fxCapEl){fxCapEl.hidden=false;
const d=fxData.fx_date?' · 日期 '+fxData.fx_date:'';
fxCapEl.textContent='参考汇率：1 USDT = '+fmtPriceBig(usdtUsd)+' USD (Kraken) · 1 USD = '+fmtPriceBig(usdJpy)+' JPY (ECB/IBKR)'+d;}}
document.querySelectorAll('#ccy-tabs .seg-btn').forEach(btn=>{
btn.addEventListener('click',()=>{if(btn.disabled)return;activeCcy=btn.dataset.ccy;
document.querySelectorAll('#ccy-tabs .seg-btn').forEach(b=>b.classList.toggle('active',b===btn));
renderHeroCurrency();});});

/* Net Worth Area Chart (24h / 7d / 30d / all) */
let activeTf='7d';
const nwSvg=document.querySelector('#nw-svg');
const nwWrap=document.querySelector('#nw-wrap');
const nwEmpty=document.querySelector('#nw-empty');
const nwMetaStart=document.querySelector('#nw-start');
const nwMetaEnd=document.querySelector('#nw-end');
const nwReadout=document.querySelector('#nw-readout');
const tfDeltaEl=document.querySelector('#tf-delta');
const nwCross=document.querySelector('#nw-crosshair');
const nwHoverDot=document.querySelector('#nw-hover-dot');
let chartPts=[];let chartCoords=[];

function pickDefaultTf(){
if(!historyData)return '7d';
for(const k of ['7d','30d','all','24h']){
const w=historyData[k];if(w&&w.points&&w.points.length>=2)return k;}
return 'all';}
activeTf=pickDefaultTf();
document.querySelectorAll('#tf-tabs .seg-btn').forEach(b=>b.classList.toggle('active',b.dataset.tf===activeTf));

function renderChart(){
if(!nwSvg)return;
const w=historyData&&historyData[activeTf];
const pts=w&&Array.isArray(w.points)?w.points:[];
chartPts=pts;chartCoords=[];
if(tfDeltaEl){
tfDeltaEl.className='delta-badge';
if(!w||!pts.length){tfDeltaEl.textContent='等待更多快照';}
else if(w.comparable&&w.delta_usdt!==null&&w.delta_pct!==null){
const dBig=toBig(w.delta_usdt)||0n;
const sign=dBig>0n?'+':'';
tfDeltaEl.classList.add(dBig>0n?'up':(dBig<0n?'down':'flat'));
tfDeltaEl.replaceChildren();
const dRaw=sign+fmtMoney(dBig)+' USDT';
tfDeltaEl.appendChild(maskSpan(dRaw));
tfDeltaEl.appendChild(document.createTextNode(' ('+sign+w.delta_pct+'%)'));
}else{tfDeltaEl.textContent='覆盖账户数变动，暂不计算区间涨跌';}}
if(pts.length<2){
if(nwWrap)nwWrap.hidden=true;
if(nwEmpty){nwEmpty.hidden=false;
nwEmpty.textContent=pts.length===1?'当前仅 1 份历史快照（'+pts[0].t+' · 覆盖 '+pts[0].cov+'/'+pts[0].total+' 账户），再刷新产生更多快照后自动绘制曲线。':'暂无可绘制的历史快照序列。';}
return;}
if(nwWrap)nwWrap.hidden=false;
if(nwEmpty)nwEmpty.hidden=true;
const vals=pts.map(p=>Number(p.v));
let min=Math.min(...vals),max=Math.max(...vals);
if(min===max){min=min*0.99;max=max*1.01;}
const pad=(max-min)*0.12;min-=pad;max+=pad;
const W=560,H=124,top=10;
chartCoords=pts.map((p,i)=>({
x:(i/(pts.length-1))*W,
y:top+(1-(Number(p.v)-min)/(max-min||1))*(H-top),
p}));
const areaParts=chartCoords.map((c,i)=>(i?'L':'M')+c.x.toFixed(1)+','+c.y.toFixed(1));
const fullLine=areaParts.join(' ');
const areaEl=document.querySelector('#nw-area');
if(areaEl)areaEl.setAttribute('d',fullLine+' L'+W+','+(H+14)+' L0,'+(H+14)+' Z');
const segBox=document.querySelector('#nw-segments');
if(segBox){
segBox.replaceChildren();
for(let i=0;i<chartCoords.length-1;i++){
const a=chartCoords[i],b=chartCoords[i+1];
const isPartial=Boolean(a.p.partial||b.p.partial);
const ln=document.createElementNS('http://www.w3.org/2000/svg','line');
ln.setAttribute('x1',a.x.toFixed(1));ln.setAttribute('y1',a.y.toFixed(1));
ln.setAttribute('x2',b.x.toFixed(1));ln.setAttribute('y2',b.y.toFixed(1));
ln.setAttribute('class',isPartial?'nw-line-partial':'nw-line');
segBox.appendChild(ln);}}
const last=chartCoords[chartCoords.length-1];
const endDot=document.querySelector('#nw-end-dot');
if(endDot){endDot.setAttribute('cx',last.x.toFixed(1));endDot.setAttribute('cy',last.y.toFixed(1));}
if(nwMetaStart)nwMetaStart.textContent=pts[0].t+' · 覆盖 '+pts[0].cov+'/'+pts[0].total;
if(nwMetaEnd)nwMetaEnd.textContent=pts[pts.length-1].t+' · 覆盖 '+pts[pts.length-1].cov+'/'+pts[pts.length-1].total;
if(nwCross)nwCross.setAttribute('visibility','hidden');
if(nwHoverDot)nwHoverDot.setAttribute('visibility','hidden');
if(nwReadout)nwReadout.hidden=true;}

document.querySelectorAll('#tf-tabs .seg-btn').forEach(btn=>{btn.addEventListener('click',()=>{
activeTf=btn.dataset.tf;
document.querySelectorAll('#tf-tabs .seg-btn').forEach(b=>b.classList.toggle('active',b===btn));
renderChart();});});

if(nwSvg){
function showScrub(clientX){
if(!chartCoords.length)return;
const rect=nwSvg.getBoundingClientRect();
const ratio=Math.max(0,Math.min(1,(clientX-rect.left)/rect.width));
const idx=Math.round(ratio*(chartCoords.length-1));
const c=chartCoords[idx];
if(nwCross){nwCross.setAttribute('x1',c.x.toFixed(1));nwCross.setAttribute('x2',c.x.toFixed(1));nwCross.setAttribute('visibility','visible');}
if(nwHoverDot){nwHoverDot.setAttribute('cx',c.x.toFixed(1));nwHoverDot.setAttribute('cy',c.y.toFixed(1));nwHoverDot.setAttribute('visibility','visible');}
if(nwReadout){nwReadout.hidden=false;nwReadout.replaceChildren();
nwReadout.appendChild(makeEl('span','',c.p.t));
nwReadout.appendChild(maskSpan('≈ '+c.p.v+' USDT'));
nwReadout.appendChild(document.createTextNode(' · '+c.p.cov+'/'+c.p.total+(c.p.partial?' 局部':'')));}}
nwSvg.addEventListener('pointermove',e=>showScrub(e.clientX));
nwSvg.addEventListener('pointerleave',()=>{
if(nwCross)nwCross.setAttribute('visibility','hidden');
if(nwHoverDot)nwHoverDot.setAttribute('visibility','hidden');
if(nwReadout)nwReadout.hidden=true;});}

/* 3-Dimension SVG Donut Chart */
let activeDim='coin';
const donutSvg=document.querySelector('#donut-svg');
const donutLegend=document.querySelector('#donut-legend');
const allocNoteEl=document.querySelector('#alloc-note');
const allocTableBody=document.querySelector('#alloc-table-body');
const allocPill=document.querySelector('#alloc-unit-pill');
function pickDefaultDim(){
if(!allocData)return 'exchange';
if(allocData.coin&&allocData.coin.items&&allocData.coin.items.length)return 'coin';
if(allocData.bucket&&allocData.bucket.items&&allocData.bucket.items.length)return 'bucket';
return 'exchange';}
activeDim=pickDefaultDim();
document.querySelectorAll('#alloc-tabs .seg-btn').forEach(b=>b.classList.toggle('active',b.dataset.dim===activeDim));

function renderDonut(){
if(!donutSvg||!donutLegend||!allocData)return;
const dimObj=allocData[activeDim]||{items:[],note:'',unit:'',center_label:''};
const items=dimObj.items||[];
donutSvg.replaceChildren();donutLegend.replaceChildren();
if(allocTableBody)allocTableBody.replaceChildren();
if(allocNoteEl)allocNoteEl.textContent=dimObj.note||'';
if(allocPill)allocPill.textContent=dimObj.unit||'';
const r=48,cx=68,cy=68,circ=2*Math.PI*r;
const bg=document.createElementNS('http://www.w3.org/2000/svg','circle');
bg.setAttribute('cx',cx);bg.setAttribute('cy',cy);bg.setAttribute('r',r);
bg.setAttribute('fill','none');bg.setAttribute('stroke','currentColor');bg.setAttribute('stroke-opacity','0.09');bg.setAttribute('stroke-width','15');
donutSvg.appendChild(bg);
const arcs=[];const rows=[];
let offset=0;
items.forEach((it,idx)=>{
const pct=Number(it.pct)||0;if(pct<=0)return;
const segLen=Math.max(1,(pct/100)*circ);
const arc=document.createElementNS('http://www.w3.org/2000/svg','circle');
arc.setAttribute('cx',cx);arc.setAttribute('cy',cy);arc.setAttribute('r',r);
arc.setAttribute('fill','none');arc.setAttribute('stroke',it.color);arc.setAttribute('stroke-width','15');
arc.setAttribute('stroke-dasharray',Math.max(0.5,segLen-(items.length>1?2:0)).toFixed(2)+' '+circ.toFixed(2));
arc.setAttribute('stroke-dashoffset',(-offset).toFixed(2));
arc.setAttribute('transform','rotate(-90 '+cx+' '+cy+')');
arc.setAttribute('class','donut-arc');
const titleEl=document.createElementNS('http://www.w3.org/2000/svg','title');
titleEl.textContent=it.name+': '+it.value+' '+it.unit+' ('+it.pct+'%)';
arc.appendChild(titleEl);
donutSvg.appendChild(arc);arcs.push(arc);offset+=segLen;

const row=makeEl('div','legend-row');row.tabIndex=0;
const nm=makeEl('span','legend-name');
const sw=makeEl('span','swatch');sw.style.background=it.color;
nm.appendChild(sw);nm.appendChild(document.createTextNode(it.name));
const val=makeEl('span','legend-val',it.pct+'%');
row.append(nm,val);donutLegend.appendChild(row);rows.push(row);

if(allocTableBody){const tr=document.createElement('tr');
tr.appendChild(makeEl('td','',it.name));
const tdV=makeEl('td','num');tdV.appendChild(maskSpan(it.value+' '+it.unit));
tr.appendChild(tdV);tr.appendChild(makeEl('td','num',it.pct+'%'));allocTableBody.appendChild(tr);}

const hi=(on)=>{arcs.forEach((a,j)=>{a.classList.toggle('dim',on&&j!==idx);a.classList.toggle('hi',on&&j===idx);});
rows.forEach((rw,j)=>rw.classList.toggle('hi',on&&j===idx));
cVal.textContent=on?it.pct+'%':(masked?'••••':(dimObj.center_val||items.length+' 项'));
cLbl.textContent=on?it.name:(dimObj.center_label||'');};
arc.addEventListener('pointerenter',()=>hi(true));arc.addEventListener('pointerleave',()=>hi(false));
row.addEventListener('pointerenter',()=>hi(true));row.addEventListener('pointerleave',()=>hi(false));
row.addEventListener('focus',()=>hi(true));row.addEventListener('blur',()=>hi(false));});
const cVal=document.createElementNS('http://www.w3.org/2000/svg','text');
cVal.setAttribute('x',cx);cVal.setAttribute('y',cy-2);cVal.setAttribute('class','donut-center-val');
cVal.textContent=masked?'••••':(dimObj.center_val||items.length+' 项');
const cLbl=document.createElementNS('http://www.w3.org/2000/svg','text');
cLbl.setAttribute('x',cx);cLbl.setAttribute('y',cy+14);cLbl.setAttribute('class','donut-center-lbl');
cLbl.textContent=dimObj.center_label||'';
donutSvg.append(cVal,cLbl);
if(!items.length){donutLegend.appendChild(makeEl('div','empty','暂无分布数据'));}}
document.querySelectorAll('#alloc-tabs .seg-btn').forEach(btn=>{btn.addEventListener('click',()=>{
activeDim=btn.dataset.dim;
document.querySelectorAll('#alloc-tabs .seg-btn').forEach(b=>b.classList.toggle('active',b===btn));
renderDonut();});});

/* Exchange Card Click-to-Filter (Global Sync) */
const posFilter=document.querySelector('#position-account-filter');
const accountFilter=document.querySelector('#account-filter');
const filterBanner=document.querySelector('#active-filter-banner');
const filterBannerText=document.querySelector('#active-filter-text');
const filterClearBtn=document.querySelector('#clear-account-filter');
function syncAccountSelection(id){
if(accountFilter)accountFilter.value=id;
if(posFilter)posFilter.value=id;
document.querySelectorAll('.account-card[data-account-card]').forEach(c=>{
c.classList.toggle('selected',Boolean(id)&&c.dataset.accountCard===id);});
if(filterBanner&&filterBannerText){
const selCard=id?document.querySelector('.account-card[data-account-card="'+id+'"]'):null;
const label=selCard?selCard.dataset.accountLabel:id;
filterBanner.hidden=!id;filterBannerText.textContent='已筛选：'+label;}
renderPositions();filterHoldings();}
document.querySelectorAll('.account-card[data-account-card]').forEach(card=>{
card.addEventListener('click',e=>{
if(e.target.closest('details,summary,a,button'))return;
const id=card.dataset.accountCard;
const current=accountFilter?accountFilter.value:'';
syncAccountSelection(current===id?'':id);});});
if(filterClearBtn)filterClearBtn.addEventListener('click',()=>syncAccountSelection(''));

/* Positions: Hedge Netting + Risk Summary + Leg Expansion */
const posBody=document.querySelector('#position-rows');
const hedgeToggle=document.querySelector('#hedge-netting');
const rawPosRows=posBody?Array.from(posBody.querySelectorAll('tr[data-account]')):[];
let posSort={key:'pnl',dir:'desc'};
const expandedPosKeys=new Set();

function clonePosRow(r){
const tr=r.cloneNode(true);
tr.querySelectorAll('.maskable').forEach(el=>{if(el.dataset.raw===undefined)el.dataset.raw=el.textContent;el.textContent=masked?'••••••':el.dataset.raw;});
return tr;}

function renderPositions(){
if(!posBody)return;
const acct=posFilter?posFilter.value:'';
const hedged=hedgeToggle&&hedgeToggle.checked;
const filtered=rawPosRows.filter(r=>!acct||r.dataset.account===acct);
posBody.replaceChildren();
let items=[];
if(hedged){
const buckets=new Map();
filtered.forEach(r=>{
const k=r.dataset.account+'|'+r.dataset.symbol+'|'+(r.dataset.pnlCurrency||'USDT');
if(!buckets.has(k))buckets.set(k,[]);
buckets.get(k).push(r);});
buckets.forEach((legs,k)=>{
const hasLong=legs.some(l=>l.dataset.side==='long');
const hasShort=legs.some(l=>l.dataset.side==='short');
if(legs.length===2&&hasLong&&hasShort){
const lng=legs.find(l=>l.dataset.side==='long');
const sht=legs.find(l=>l.dataset.side==='short');
const qL=toBig(lng.dataset.size)||0n,qS=toBig(sht.dataset.size)||0n;
const netQ=qL-qS;const absNet=netQ<0n?-netQ:netQ;
const pnlL=toBig(lng.dataset.pnl)||0n,pnlS=toBig(sht.dataset.pnl)||0n;
const netPnl=pnlL+pnlS;
const mL=toBig(lng.dataset.margin),mS=toBig(sht.dataset.margin);
const totM=(mL||0n)+(mS||0n);
const nL=toBig(lng.dataset.notional),nS=toBig(sht.dataset.notional);
const totN=(nL||0n)+(nS||0n);
const roe=(totM>0n)?(netPnl*100n*100n/totM):null;
const liqVals=legs.map(l=>toBig(l.dataset.liqDist)).filter(x=>x!==null);
const minLiq=liqVals.length?liqVals.reduce((a,b)=>a<b?a:b):null;
items.push({type:'hedge',key:k,legs:[lng,sht],symbol:lng.dataset.symbol,
accountLabel:lng.dataset.accountLabel,category:lng.dataset.category,
leverage:lng.dataset.leverage,marginMode:lng.dataset.marginMode,
currency:lng.dataset.pnlCurrency||'USDT',netQ,absNet,qL,qS,mark:lng.dataset.mark,
liqDist:minLiq,notional:totN,margin:totM,pnl:netPnl,roe});
}else{legs.forEach(l=>items.push({type:'raw',row:l,symbol:l.dataset.symbol,size:toBig(l.dataset.size),pnl:toBig(l.dataset.pnl)}));}});
}else{
filtered.forEach(l=>items.push({type:'raw',row:l,symbol:l.dataset.symbol,size:toBig(l.dataset.size),pnl:toBig(l.dataset.pnl)}));}
const mult=posSort.dir==='asc'?1:-1;
items.sort((a,b)=>{
if(posSort.key==='symbol')return mult*a.symbol.localeCompare(b.symbol);
const av=posSort.key==='size'?(a.type==='hedge'?a.absNet:a.size):(a.pnl);
const bv=posSort.key==='size'?(b.type==='hedge'?b.absNet:b.size):(b.pnl);
if(av===null)return bv!==null?1:0;if(bv===null)return -1;
return av===bv?0:(av>bv?mult:-mult);});
let visibleCount=0;
items.forEach(it=>{
if(it.type==='raw'){posBody.appendChild(clonePosRow(it.row));visibleCount++;return;}
visibleCount++;
const isOpen=expandedPosKeys.has(it.key);
const tr=makeEl('tr','click-row'+(isOpen?' expanded':''));
const td1=document.createElement('td');const wrap1=makeEl('div','coin');
const chev=document.createElementNS('http://www.w3.org/2000/svg','svg');
chev.setAttribute('viewBox','0 0 24 24');chev.setAttribute('fill','none');chev.setAttribute('stroke','currentColor');
chev.setAttribute('stroke-width','2');chev.setAttribute('class','chev');
const pth=document.createElementNS('http://www.w3.org/2000/svg','path');pth.setAttribute('d','M9 6l6 6-6 6');chev.appendChild(pth);
wrap1.append(chev,makeEl('strong','',it.symbol));td1.appendChild(wrap1);
const td2=document.createElement('td');td2.appendChild(document.createTextNode(it.accountLabel));
td2.appendChild(makeEl('span','scope',it.category+' · 双腿锁仓'));
const sideLbl=it.netQ>0n?'对冲净多':(it.netQ<0n?'对冲净空':'完全锁仓');
const levTxt=it.leverage?' '+fmtQty(toBig(it.leverage))+'x':'';
const td3=document.createElement('td');
td3.appendChild(makeEl('span','side-badge hedge',sideLbl+levTxt));
if(it.marginMode)td3.appendChild(makeEl('span','sub-num',it.marginMode==='cross'?'全仓':'逐仓'));
const td4=makeEl('td','num');
td4.appendChild(maskSpan((it.netQ>0n?'+':(it.netQ<0n?'-':''))+fmtQty(it.absNet)));
td4.appendChild(makeEl('span','sub-num','多 '+fmtQty(it.qL)+' / 空 '+fmtQty(it.qS)));
const td5=makeEl('td','num',it.mark?fmtPriceBig(toBig(it.mark)):'—');
const td6=makeEl('td','num');
if(it.liqDist!==null){
const pctNum=Number(it.liqDist)/1e18;const cls=pctNum>=40?'safe':(pctNum>=15?'caution':'danger');
const lc=makeEl('span','liq-cell');lc.appendChild(document.createTextNode(pctNum>999?'>999%':pctNum.toFixed(1)+'%'));
const trk=makeEl('span','liq-track');const fl=makeEl('span','liq-fill '+cls);
fl.style.width=Math.max(4,Math.min(100,pctNum))+'%';trk.appendChild(fl);lc.appendChild(trk);td6.appendChild(lc);
}else{td6.textContent='—';}
const td7=makeEl('td','num');
if(it.margin>0n){td7.appendChild(maskSpan('保证金 '+fmtMoney(it.margin)));if(it.notional>0n)td7.appendChild(makeEl('span','sub-num','双腿名义 '+fmtMoney(it.notional)));}
else if(it.notional>0n){td7.appendChild(maskSpan('双腿名义 '+fmtMoney(it.notional)));}
else{td7.textContent='—';}
const td8=makeEl('td','num');
const pnlSign=it.pnl>0n?'+':'';
const pnlCls=it.pnl>0n?'pnl-pos':(it.pnl<0n?'pnl-neg':'');
const pnlSp=makeEl('span',pnlCls);pnlSp.appendChild(maskSpan(pnlSign+fmtMoney(it.pnl)+' '+it.currency));
td8.appendChild(pnlSp);
if(it.roe!==null){const roeVal=(Number(it.roe)/100).toFixed(1);td8.appendChild(makeEl('span','sub-num','净 ROE '+(it.roe>0n?'+':'')+roeVal+'%'));}
tr.append(td1,td2,td3,td4,td5,td6,td7,td8);
tr.addEventListener('click',()=>{if(expandedPosKeys.has(it.key))expandedPosKeys.delete(it.key);else expandedPosKeys.add(it.key);renderPositions();});
posBody.appendChild(tr);
if(isOpen){
const dr=makeEl('tr','drawer-row');const dc=document.createElement('td');dc.colSpan=8;
const grid=makeEl('div','drawer-grid');const parts=makeEl('div','drawer-parts');
it.legs.forEach(leg=>{
const sTxt=leg.dataset.side==='long'?'多头腿':'空头腿';
const box=makeEl('div','drawer-part');
box.appendChild(makeEl('span','side-badge '+leg.dataset.side,sTxt));
box.appendChild(maskSpan('数量 '+fmtQty(toBig(leg.dataset.size)||0n)));
if(leg.dataset.entry)box.appendChild(makeEl('small','','均价 '+fmtPriceBig(toBig(leg.dataset.entry))));
if(leg.dataset.liq)box.appendChild(makeEl('small','','强平 '+fmtPriceBig(toBig(leg.dataset.liq))));
const lp=toBig(leg.dataset.pnl)||0n;
box.appendChild(maskSpan((lp>0n?'+':'')+fmtMoney(lp)+' '+it.currency));
parts.appendChild(box);});
grid.appendChild(parts);dc.appendChild(grid);dr.appendChild(dc);posBody.appendChild(dr);}});
const cnt=document.querySelector('#position-filter-count');if(cnt)cnt.textContent=visibleCount;
const emp=document.querySelector('#position-empty');if(emp)emp.hidden=visibleCount!==0;
// Update risk strip for currently filtered account
let longN=0n,shortN=0n,sumPnl=0n,hasUsdt=false;
filtered.forEach(r=>{if((r.dataset.pnlCurrency||'USDT')!=='USDT')return;hasUsdt=true;
const n=toBig(r.dataset.notional)||0n;const p=toBig(r.dataset.pnl)||0n;
if(r.dataset.side==='long')longN+=n;else if(r.dataset.side==='short')shortN+=n;sumPnl+=p;});
const elL=document.querySelector('#risk-long'),elS=document.querySelector('#risk-short'),elN=document.querySelector('#risk-net'),elP=document.querySelector('#risk-pnl');
if(elL&&hasUsdt){elL.textContent=masked?'••••':fmtMoney(longN);elL.dataset.raw=fmtMoney(longN);}
if(elS&&hasUsdt){elS.textContent=masked?'••••':fmtMoney(shortN);elS.dataset.raw=fmtMoney(shortN);}
if(elN&&hasUsdt){const net=longN-shortN;const nr=(net>0n?'+':'')+fmtMoney(net)+' USDT';elN.textContent=masked?'••••':nr;elN.dataset.raw=nr;elN.className='maskable '+(net>0n?'up':(net<0n?'down':''));}
if(elP&&hasUsdt){const pr=(sumPnl>0n?'+':'')+fmtMoney(sumPnl)+' USDT';elP.textContent=masked?'••••':pr;elP.dataset.raw=pr;elP.className='maskable '+(sumPnl>0n?'up':(sumPnl<0n?'down':''));}}

if(posFilter)posFilter.addEventListener('change',()=>syncAccountSelection(posFilter.value));
if(hedgeToggle)hedgeToggle.addEventListener('change',renderPositions);
document.querySelectorAll('#positions button[data-sort]').forEach(btn=>{btn.addEventListener('click',()=>{
const key=btn.dataset.sort;const dir=btn.dataset.dir==='asc'?'desc':'asc';btn.dataset.dir=dir;
posSort={key,dir};renderPositions();
btn.closest('thead').querySelectorAll('th[aria-sort]').forEach(th=>th.setAttribute('aria-sort','none'));
btn.closest('th').setAttribute('aria-sort',dir==='asc'?'ascending':'descending');});});

/* Holdings Table: Grouping + Dust + LD + Expandable Provenance Drawers */
const assetFilter=document.querySelector('#asset-filter');
const hideLd=document.querySelector('#hide-ld');
const hideDust=document.querySelector('#hide-dust');
const groupAssets=document.querySelector('#group-assets');
const tableBody=document.querySelector('#holding-rows');
const detailRows=Array.from(tableBody.querySelectorAll('tr[data-account]'));
let holdSort={key:'value',dir:'desc'};
const expandedHoldKeys=new Set();

function cmpCur(ca,cb){if(ca===cb)return 0;if(ca==='USDT')return -1;if(cb==='USDT')return 1;return (ca||'').localeCompare(cb||'');}
function sortHoldingItems(items){
const {key,dir}=holdSort;const mult=dir==='asc'?1:-1;
items.sort((a,b)=>{
if(key==='asset')return mult*a.asset.localeCompare(b.asset);
const x=a[key],y=b[key];
if(x===null||x===undefined)return (y!==null&&y!==undefined)?1:0;
if(y===null||y===undefined)return -1;
if(key==='value'&&a.currency!==b.currency)return cmpCur(a.currency,b.currency);
return x===y?0:(x>y?mult:-mult);});}

function renderChevron(){
const chev=document.createElementNS('http://www.w3.org/2000/svg','svg');
chev.setAttribute('viewBox','0 0 24 24');chev.setAttribute('fill','none');chev.setAttribute('stroke','currentColor');
chev.setAttribute('stroke-width','2');chev.setAttribute('class','chev');
const pth=document.createElementNS('http://www.w3.org/2000/svg','path');pth.setAttribute('d','M9 6l6 6-6 6');chev.appendChild(pth);
return chev;}

function makeChangeCell(chgBig){
const td=makeEl('td','num');
if(chgBig===null||chgBig===undefined){td.textContent='—';td.style.color='var(--muted)';return td;}
const v=Number(chgBig)/1e18;const cls=v>0?'up':(v<0?'down':'flat');
td.appendChild(makeEl('span','chg-pill '+cls,(v>0?'+':'')+v.toFixed(2)+'%'));
return td;}

function makeWeightCell(usdtBig){
const td=makeEl('td','num');
if(usdtBig===null||portfolioTotalBig===null||portfolioTotalBig<=0n||usdtBig<=0n){td.textContent='—';td.style.color='var(--muted)';return td;}
const pct=Number(usdtBig*10000n/portfolioTotalBig)/100;
const wrap=makeEl('span','weight-cell');
wrap.appendChild(makeEl('span','',pct<0.05?'<0.1%':pct.toFixed(1)+'%'));
const trk=makeEl('span','w-track');const fl=makeEl('span','w-fill');
fl.style.width=Math.max(2,Math.min(100,pct))+'%';trk.appendChild(fl);wrap.appendChild(trk);td.appendChild(wrap);
return td;}

function filterHoldings(){
const q=assetFilter?assetFilter.value.trim().toLowerCase():'';
const acct=accountFilter?accountFilter.value:'';
const grouped=groupAssets&&groupAssets.checked;
const dustOn=hideDust&&hideDust.checked&&!q;
if(hideLd){hideLd.disabled=grouped;hideLd.parentElement.style.opacity=grouped?'0.5':'1';}
tableBody.replaceChildren();
let items=[];let hiddenDustCnt=0;let srcCount=0;
if(grouped){
const buckets=new Map();
detailRows.forEach(row=>{
if(row.dataset.ld==='true')return;
if(acct&&row.dataset.account!==acct)return;
srcCount++;
const rawAsset=row.dataset.asset||'';const k=rawAsset.toUpperCase();
if(!buckets.has(k))buckets.set(k,{asset:rawAsset,key:'g:'+k,qty:0n,usdt:0n,usdtCnt:0,usd:0n,usdCnt:0,totalCnt:0,
unitPrice:null,change24h:null,category:row.dataset.category||'',badgeCls:row.dataset.badgeCls||'',badgeText:row.dataset.badgeText||rawAsset.slice(0,3),accts:new Set(),parts:[]});
const b=buckets.get(k);b.totalCnt++;
const qBig=toBig(row.dataset.quantity)||0n;b.qty+=qBig;
const uBig=toBig(row.dataset.usdt);
if(uBig!==null){b.usdt+=uBig;b.usdtCnt++;}
else if(row.dataset.currency==='USD'&&toBig(row.dataset.value)!==null){b.usd+=toBig(row.dataset.value);b.usdCnt++;}
if(b.unitPrice===null&&row.dataset.unitPrice)b.unitPrice=toBig(row.dataset.unitPrice);
if(b.change24h===null&&row.dataset.change24h)b.change24h=toBig(row.dataset.change24h);
const accLabel=row.dataset.accountLabel||row.dataset.account;b.accts.add(accLabel);
b.parts.push({label:accLabel+' '+(row.dataset.scope||''),qty:qBig,val:uBig,cur:uBig!==null?'USDT':row.dataset.currency,prov:row.dataset.provenance||''});});
buckets.forEach(b=>{
if(q&&!b.asset.toLowerCase().includes(q))return;
const isDust=dustOn&&b.usdtCnt===b.totalCnt&&b.usdt<dustThresholdBig;
if(isDust){hiddenDustCnt++;return;}
let valBig=null,valText='—',cur='',usdtBig=null;
if(b.usdtCnt>0){cur='USDT';valBig=b.usdt;usdtBig=b.usdt;
valText='≈ '+fmtMoney(b.usdt)+' USDT'+(b.usdtCnt<b.totalCnt?' ('+b.usdtCnt+'/'+b.totalCnt+')':'');}
else if(b.usdCnt===b.totalCnt&&b.usdCnt>0){cur='USD';valBig=b.usd;valText='$'+fmtMoney(b.usd)+' USD';}
b.parts.sort((x,y)=>(y.val||0n)>(x.val||0n)?1:((y.val||0n)<(x.val||0n)?-1:0));
items.push({type:'group',key:b.key,asset:b.asset,quantity:b.qty,value:valBig,weight:usdtBig,price:b.unitPrice,
change24h:b.change24h,currency:cur,valText,category:b.category,badgeCls:b.badgeCls,badgeText:b.badgeText,
sub:b.totalCnt>1?'合并 '+b.totalCnt+' 笔 · '+Array.from(b.accts).join('、'):Array.from(b.accts).join('、')+' · '+(b.parts[0]?b.parts[0].label.slice(Array.from(b.accts)[0].length+1):''),parts:b.parts});});
}else{
detailRows.forEach((row,idx)=>{
if(hideLd&&hideLd.checked&&row.dataset.ld==='true'&&!q.startsWith('ld'))return;
if(acct&&row.dataset.account!==acct)return;
if(q&&!row.dataset.asset.toLowerCase().includes(q))return;
const uBig=toBig(row.dataset.usdt);
if(dustOn&&row.dataset.ld!=='true'&&uBig!==null&&uBig<dustThresholdBig){hiddenDustCnt++;return;}
items.push({type:'detail',key:'d:'+idx,row,asset:row.dataset.asset,quantity:toBig(row.dataset.quantity),
value:toBig(row.dataset.value),weight:uBig,price:toBig(row.dataset.unitPrice),
change24h:toBig(row.dataset.change24h),currency:row.dataset.currency||''});});}

sortHoldingItems(items);
items.forEach(it=>{
const isOpen=expandedHoldKeys.has(it.key);
if(it.type==='detail'){
const tr=it.row.cloneNode(true);tr.hidden=false;tr.classList.add('click-row');if(isOpen)tr.classList.add('expanded');
tr.querySelectorAll('.maskable').forEach(el=>{if(el.dataset.raw===undefined)el.dataset.raw=el.textContent;el.textContent=masked?'••••••':el.dataset.raw;});
tr.addEventListener('click',()=>{if(expandedHoldKeys.has(it.key))expandedHoldKeys.delete(it.key);else expandedHoldKeys.add(it.key);filterHoldings();});
tableBody.appendChild(tr);
if(isOpen){const dr=makeEl('tr','drawer-row');const dc=document.createElement('td');dc.colSpan=6;
const prov=makeEl('div','drawer-prov','来源与口径：'+(it.row.dataset.provenance||'—'));dc.appendChild(prov);dr.appendChild(dc);tableBody.appendChild(dr);}
return;}
const tr=makeEl('tr','click-row'+(isOpen?' expanded':''));
const td1=document.createElement('td');const cWrap=makeEl('div','coin');
cWrap.appendChild(renderChevron());
cWrap.appendChild(makeEl('span','coin-mark '+it.badgeCls,it.badgeText));
const cTxt=makeEl('div','coin-text');const cLn=makeEl('div','coin-line');
cLn.appendChild(makeEl('span','',it.asset));
if(it.category)cLn.appendChild(makeEl('span','cat-tag',it.category));
cTxt.append(cLn,makeEl('span','scope',it.sub));cWrap.appendChild(cTxt);td1.appendChild(cWrap);
const td2=makeEl('td','num',fmtPriceBig(it.price));
const td3=makeChangeCell(it.change24h);
const td4=makeEl('td','num');td4.appendChild(maskSpan(fmtQty(it.quantity)));
const td5=makeEl('td','num');const strong=document.createElement('strong');strong.appendChild(maskSpan(it.valText));td5.appendChild(strong);
const td6=makeWeightCell(it.weight);
tr.append(td1,td2,td3,td4,td5,td6);
tr.addEventListener('click',()=>{if(expandedHoldKeys.has(it.key))expandedHoldKeys.delete(it.key);else expandedHoldKeys.add(it.key);filterHoldings();});
tableBody.appendChild(tr);
if(isOpen){
const dr=makeEl('tr','drawer-row');const dc=document.createElement('td');dc.colSpan=6;
const grid=makeEl('div','drawer-grid');const parts=makeEl('div','drawer-parts');
it.parts.forEach(p=>{
const box=makeEl('div','drawer-part');
box.appendChild(makeEl('strong','',p.label));
box.appendChild(maskSpan(fmtQty(p.qty)));
if(p.val!==null)box.appendChild(makeEl('small','','(≈ '+fmtMoney(p.val)+' '+p.cur+')'));
parts.appendChild(box);});
grid.appendChild(parts);
if(it.parts[0]&&it.parts[0].prov)grid.appendChild(makeEl('div','drawer-prov','口径溯源：'+it.parts[0].prov));
dc.appendChild(grid);dr.appendChild(dc);tableBody.appendChild(dr);}});

const cntEl=document.querySelector('#filter-count');
if(cntEl){
const base=grouped?(items.length+' 种币（合并自 '+srcCount+' 笔明细）'):String(items.length);
cntEl.textContent=hiddenDustCnt>0?base+' · 已隐藏 '+hiddenDustCnt+' 项小额':base;}
const emp=document.querySelector('#filter-empty');if(emp)emp.hidden=items.length!==0;}

if(accountFilter)accountFilter.addEventListener('change',()=>syncAccountSelection(accountFilter.value));
if(assetFilter)assetFilter.addEventListener('input',filterHoldings);
if(hideLd)hideLd.addEventListener('change',filterHoldings);
if(hideDust)hideDust.addEventListener('change',filterHoldings);
if(groupAssets)groupAssets.addEventListener('change',filterHoldings);
document.querySelectorAll('#holdings button[data-sort]').forEach(btn=>{btn.addEventListener('click',()=>{
const key=btn.dataset.sort;const dir=btn.dataset.dir==='asc'?'desc':'asc';btn.dataset.dir=dir;
holdSort={key,dir};filterHoldings();
btn.closest('thead').querySelectorAll('th[aria-sort]').forEach(th=>th.setAttribute('aria-sort','none'));
btn.closest('th').setAttribute('aria-sort',dir==='asc'?'ascending':'descending');});});

const isLocalServer=location.protocol==='http:'&&(location.hostname==='127.0.0.1'||location.hostname==='localhost');
/* Manual Holdings Editor Modal (Loopback Server Only) */
const manualBtn=document.querySelector('#manual-btn');
const expiredManageBtn=document.querySelector('#expired-manage-btn');
const manualModal=document.querySelector('#manual-modal');
const manualClose=document.querySelector('#manual-close');
const manualCancel=document.querySelector('#manual-cancel');
const manualListEl=document.querySelector('#manual-list');
const manualMsgEl=document.querySelector('#manual-msg');
const manualAcctEl=document.querySelector('#m-account');
const manualAssetEl=document.querySelector('#m-asset');
const manualAmtEl=document.querySelector('#m-amount');
const manualLabelEl=document.querySelector('#m-label');
const manualSettlesEl=document.querySelector('#m-settles');
const manualStrikeEl=document.querySelector('#m-strike');
const manualAddBtn=document.querySelector('#manual-add-btn');
const manualSaveBtn=document.querySelector('#manual-save-btn');
let overlayState={};let inlineState={};
function setManualMsg(txt,isErr){if(!manualMsgEl)return;manualMsgEl.textContent=txt||'';manualMsgEl.className='modal-msg'+(isErr?' err':'');}
function normalizeSettlesAt(raw){
const s=(raw||'').trim();if(!s)return null;
if(/(?:Z|[+-]\d{2}:\d{2})$/.test(s))return s;
if(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(s))return s+':00+09:00';
if(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$/.test(s))return s+'+09:00';
return s;}
function readPendingFormEntry(){
const aid=manualAcctEl?.value||'bitget-2';
const asset=(manualAssetEl?.value||'').trim();
const amount=(manualAmtEl?.value||'').trim().replace(/,/g,'');
const label=(manualLabelEl?.value||'双币赢理财').trim()||'双币赢理财';
const sRaw=(manualSettlesEl?.value||'').trim();
const strike=(manualStrikeEl?.value||'').trim().replace(/,/g,'');
if(!asset&&!amount&&!strike&&!sRaw)return {state:'empty'};
if(!asset)return {state:'error',message:'请填写币种代码（Bitget 美股代币以 r 开头，如 rGOOGL）。'};
if(!/^[A-Za-z0-9._-]{1,24}$/.test(asset))return {state:'error',message:'币种代码仅支持字母、数字、点、下划线或短横线。'};
if(!amount)return {state:'error',message:'请填写正数在途数量。'};
if(!/^\d+(?:\.\d+)?$/.test(amount)||!(Number(amount)>0))return {state:'error',message:'在途数量必须是大于 0 的数字。'};
if(strike&&(!/^\d+(?:\.\d+)?$/.test(strike)||!(Number(strike)>0)))return {state:'error',message:'目标行权价必须是大于 0 的数字。'};
const entry={asset,amount,label};
const settlesAt=normalizeSettlesAt(sRaw);
if(settlesAt)entry.settles_at=settlesAt;
if(strike)entry.strike_price=strike;
return {state:'valid',aid,entry};}
function clearManualForm(){
if(manualAssetEl)manualAssetEl.value='';
if(manualAmtEl)manualAmtEl.value='';
if(manualSettlesEl)manualSettlesEl.value='';
if(manualStrikeEl)manualStrikeEl.value='';}
function formatManualMeta(it,suffix){
const parts=[it.label];
if(it.status_note)parts.push(it.status_note);
else if(it.settles_at)parts.push('到期 '+it.settles_at);
if(it.strike_price)parts.push('行权价 '+it.strike_price);
if(!it.expired&&it.unit_price)parts.push('现价 ≈ '+it.unit_price+' USDT');
else if(!it.expired&&it.priced===false)parts.push('未匹配本所现货价（仅列示数量，未计入总额；Bitget 美股代币请用 r 前缀如 rGOOGL）');
if(suffix)parts.push(suffix);
return parts.join(' · ');}
function renderManualList(){
if(!manualListEl)return;manualListEl.replaceChildren();let total=0;
Object.keys(inlineState).forEach(aid=>{(inlineState[aid]||[]).forEach(it=>{total++;
const row=makeEl('div','manual-item'+((it.expired||(!it.expired&&it.priced===false))?' expired':''));
const meta=makeEl('div','manual-meta');
meta.appendChild(makeEl('strong','',aid+' · '+it.asset+' '+it.amount));
meta.appendChild(makeEl('small','',formatManualMeta(it,'来自 accounts.yaml，只读')));
row.appendChild(meta);manualListEl.appendChild(row);});});
Object.keys(overlayState).forEach(aid=>{(overlayState[aid]||[]).forEach((it,idx)=>{total++;
const row=makeEl('div','manual-item'+((it.expired||(!it.expired&&it.priced===false))?' expired':''));
const meta=makeEl('div','manual-meta');
meta.appendChild(makeEl('strong','',aid+' · '+it.asset+' '+it.amount));
meta.appendChild(makeEl('small','',formatManualMeta(it,'')));
const del=makeEl('button','btn','删除');del.type='button';
del.addEventListener('click',()=>{overlayState[aid].splice(idx,1);renderManualList();});
row.append(meta,del);manualListEl.appendChild(row);});});
if(!total)manualListEl.appendChild(makeEl('div','empty','当前暂无手动补录持仓，可在下方填写后直接点击「保存并刷新看板」。'));}
async function openManualModal(){
if(!manualModal)return;setManualMsg('正在读取配置…',false);
try{const res=await fetch('/api/manual-holdings',{cache:'no-store'});if(!res.ok)throw new Error('http');
const data=await res.json();overlayState=data.overlay||{};inlineState=data.inline||{};
if(manualAcctEl){manualAcctEl.replaceChildren();
(data.accounts||[]).forEach(a=>{const o=document.createElement('option');o.value=a.id;o.textContent=a.label+' ('+a.id+')';
if(a.id==='bitget-2')o.selected=true;manualAcctEl.appendChild(o);});}
renderManualList();setManualMsg('保存到私有 manual_holdings.yaml（权限 0600），不影响 API Key 配置。',false);
}catch(_){setManualMsg('无法读取本地补录接口（需通过 127.0.0.1:63329 预览服务打开）。',true);}
manualModal.showModal();}
if(isLocalServer){
if(manualBtn)manualBtn.hidden=false;
if(manualBtn)manualBtn.addEventListener('click',openManualModal);
if(expiredManageBtn)expiredManageBtn.addEventListener('click',openManualModal);}
else if(expiredManageBtn){expiredManageBtn.hidden=true;}
if(manualClose)manualClose.addEventListener('click',()=>manualModal.close());
if(manualCancel)manualCancel.addEventListener('click',()=>manualModal.close());
document.querySelectorAll('.preset-chip[data-preset]').forEach(ch=>{
ch.addEventListener('click',()=>{if(manualAssetEl)manualAssetEl.value=ch.dataset.preset;});});
if(manualAddBtn)manualAddBtn.addEventListener('click',()=>{
const pending=readPendingFormEntry();
if(pending.state==='empty'){setManualMsg('请填写币种和正数数量。',true);return;}
if(pending.state==='error'){setManualMsg(pending.message,true);return;}
if(!overlayState[pending.aid])overlayState[pending.aid]=[];
overlayState[pending.aid].push(pending.entry);
clearManualForm();
renderManualList();setManualMsg('已暂存一条，可继续录入或点击「保存并刷新看板」生效。',false);});
function cloneOverlayHoldings(){
const copy={};
Object.keys(overlayState).forEach(aid=>{copy[aid]=(overlayState[aid]||[]).slice();});
return copy;}
if(manualSaveBtn)manualSaveBtn.addEventListener('click',async()=>{
const pending=readPendingFormEntry();
if(pending.state==='error'){setManualMsg(pending.message,true);return;}
const payloadHoldings=cloneOverlayHoldings();
if(pending.state==='valid'){
if(!payloadHoldings[pending.aid])payloadHoldings[pending.aid]=[];
payloadHoldings[pending.aid].push(pending.entry);}
manualSaveBtn.disabled=true;setManualMsg('正在保存并重新生成看板…',false);
try{const res=await fetch('/api/manual-holdings',{method:'POST',headers:{'Content-Type':'application/json'},
body:JSON.stringify({holdings:payloadHoldings})});
const data=await res.json().catch(()=>({}));
if(!res.ok){setManualMsg('保存失败：'+(data.error||'参数无效'),true);manualSaveBtn.disabled=false;return;}
overlayState=payloadHoldings;clearManualForm();
location.reload();
}catch(_){setManualMsg('网络或服务异常，请重试。',true);manualSaveBtn.disabled=false;}});
[manualAssetEl,manualAmtEl,manualLabelEl,manualStrikeEl].forEach(el=>{
if(el)el.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();if(manualSaveBtn)manualSaveBtn.click();}});});

/* Initial render */
applyPrivacy();renderHeroCurrency();renderChart();renderDonut();renderPositions();filterHoldings();

/* Loopback Live Refresh with Elapsed Timer & Error Banner */
const reloadBtn=document.querySelector('#reload');
const reloadLabel=document.querySelector('#reload-label');
const autoBadge=document.querySelector('#auto-refresh-badge');
const errBanner=document.querySelector('#refresh-error-banner');
const errText=document.querySelector('#refresh-error-text');
let lastMtime=null;
function showErr(code){if(!errBanner||!errText)return;if(!code){errBanner.hidden=true;return;}
errBanner.hidden=false;errText.textContent='上次刷新返回错误码：'+code+'（请检查网络、钥匙串权限或运行 bash scripts/verify.sh）';}
function fmtInterval(sec){return sec>=60?'每 '+Math.round(sec/60)+' 分钟自动刷新':'每 '+sec+' 秒自动刷新';}
async function pollUntilDone(){
const t0=Date.now();
for(let i=0;i<180;i++){await new Promise(r=>setTimeout(r,1500));
try{const res=await fetch('/api/status',{cache:'no-store'});if(!res.ok)break;
const st=await res.json();const elap=st.elapsed_sec!==undefined?st.elapsed_sec:Math.round((Date.now()-t0)/1000);
if(reloadLabel)reloadLabel.textContent='刷新中… '+elap+'s';
if(!st.refreshing){if(st.last_error){showErr(st.last_error);break;}location.reload();return;}}catch(_){break;}}
if(reloadBtn)reloadBtn.disabled=false;if(reloadLabel)reloadLabel.textContent='刷新实时数据';}
if(isLocalServer){
fetch('/api/status',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(st=>{
if(!st)return;lastMtime=st.last_mtime;showErr(st.last_error);
if(st.auto_refresh_sec>0&&autoBadge)autoBadge.textContent=' · '+fmtInterval(st.auto_refresh_sec);
}).catch(()=>{});
setInterval(()=>{fetch('/api/status',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(st=>{
if(st&&lastMtime!==null&&st.last_mtime>lastMtime&&!st.refreshing)location.reload();}).catch(()=>{});},15000);}
if(reloadBtn)reloadBtn.addEventListener('click',async()=>{
if(!isLocalServer){location.reload();return;}
showErr(null);reloadBtn.disabled=true;if(reloadLabel)reloadLabel.textContent='正在启动探测…';
try{const res=await fetch('/api/refresh',{method:'POST',cache:'no-store'});
if(res.ok){await pollUntilDone();return;}
showErr('refresh_http_'+res.status);
}catch(_){showErr('refresh_network_error');}
reloadBtn.disabled=false;if(reloadLabel)reloadLabel.textContent='刷新实时数据';});
"""

PAGE = """<!doctype html><html lang="zh-CN" data-theme="dark"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline';
script-src '__SCRIPT_HASH__'; base-uri 'none'; form-action 'none'; connect-src 'self'">
<title>Portfolio · 交易所资产总览</title><style>__STYLE__</style></head>
<body><div class="shell">
<header class="topbar">
<div class="brand-group">
<a class="brand" href="#overview"><span class="brand-mark">__LOGO__</span><span>Portfolio</span></a>
<span class="sync-pill"><span class="sync-dot __SYNC_TONE__"></span><span>__READ__ / __COUNT__ 账户只读 · __TIME__<span id="auto-refresh-badge"></span></span></span>
</div>
<div class="topbar-actions">
<details class="boundary-drawer"><summary class="btn btn-icon" title="查看口径与 API 覆盖边界">__INFO__<span>口径说明</span></summary>
<div class="boundary-popover"><strong>互斥钱包汇总与 API 覆盖边界</strong>
组合参考总资产按各所官方多钱包汇总与独立理财/资金账户去重计算，不把同一资产的钱包与理财重复相加，也不把合约名义价值或未实现盈亏二次加进总额。Bitget 官方 OpenAPI 仅开放活期/定期、鲨鱼鳍、链上赚币与 Cash+，未提供双币赢（Dual Investment）持仓查询接口；API 未开放持仓可在配置文件 <code>manual_holdings</code> 中补录。币安美股（<code>EQ_*</code>）已通过官方资金账户只读接口展开并估值。历史净值曲线 100% 源自本地真实快照，零虚构插值。</div></details>
<button id="manual-btn" class="btn btn-icon" type="button" hidden title="管理 Bitget 双币赢等 API 未开放持仓补录（带到期自动停计）">__PLUS__<span>补录持仓</span></button>
<button id="privacy-toggle" class="btn btn-icon" type="button" aria-pressed="false" title="隐藏或显示具体金额"><span id="icon-eye">__EYE__</span><span id="icon-eye-off" hidden>__EYE_OFF__</span><span id="privacy-label">隐藏金额</span></button>
<button id="theme-toggle" class="btn btn-icon" type="button" aria-pressed="false" title="切换暗色或亮色主题"><span id="icon-sun">__SUN__</span><span id="icon-moon" hidden>__MOON__</span><span id="theme-label">亮色</span></button>
<button id="reload" class="btn btn-primary" type="button" title="本地预览服务下立即拉取最新交易所数据；直接打开文件时仅重载快照">__REFRESH__<span id="reload-label">刷新实时数据</span></button>
</div>
</header>
<div id="refresh-error-banner" class="refresh-banner" role="alert" hidden>__WARN__<span id="refresh-error-text"></span></div>
<main id="portfolio-main" data-history="__HISTORY_JSON__" data-alloc="__ALLOC_JSON__" data-fx="__FX_JSON__" data-total-usdt="__TOTAL_USDT_RAW__" data-dust-threshold="__DUST_RAW__">
<div class="subnav">
<div class="view-tabs" id="view-tabs" role="tablist" aria-label="视图切换">
<button class="view-tab active" data-view="all" type="button">__NAV1__总览</button>
<button class="view-tab" data-view="holdings" type="button">__NAV3__持仓</button>
<button class="view-tab" data-view="positions" type="button">__NAV_POS__合约</button>
<button class="view-tab" data-view="diagnostics" type="button">__NAV4__详情</button>
</div>
__MOVERS__
</div>
<section id="overview" class="overview-grid" aria-label="投资组合总览">
<div class="panel">
<div class="panel-head">
<div>
<div class="hero-title-row"><h1>__HERO_TITLE__</h1><span class="pill">__HERO_PILL__</span></div>
<div class="money maskable-host" id="portfolio-value">__TOTAL__<span class="currency">__TOTAL_CURRENCY__</span></div>
<p class="fx-caption" id="fx-caption" hidden></p>
<div class="delta-row"><span class="delta-badge" id="tf-delta">—</span><p class="hero-caption">__TOTAL_NOTE__</p></div>
__USDT__ __BROKER_STRIP__
</div>
<div class="hero-controls">
<div class="seg-control" id="ccy-tabs" role="group" aria-label="显示计价口径" title="__FX_TIP__">
<button class="seg-btn active" data-ccy="native" type="button">原始分类</button>
<button class="seg-btn" data-ccy="usd" type="button"__FX_DISABLED__>折合 USD</button>
<button class="seg-btn" data-ccy="jpy" type="button"__FX_DISABLED__>折合 JPY</button>
</div>
<div class="seg-control" id="tf-tabs" role="group" aria-label="净值曲线时间周期">
<button class="seg-btn" data-tf="24h" type="button">24H</button>
<button class="seg-btn active" data-tf="7d" type="button">7D</button>
<button class="seg-btn" data-tf="30d" type="button">30D</button>
<button class="seg-btn" data-tf="all" type="button">ALL</button>
</div>
</div>
</div>
<div class="nw-wrap" id="nw-wrap" hidden>
<div class="nw-readout num" id="nw-readout" hidden></div>
<svg class="nw-svg" id="nw-svg" viewBox="0 0 560 140" aria-label="历史快照净值曲线">
<defs><linearGradient id="nwAreaGrad" x1="0" y1="0" x2="0" y2="1">
<stop offset="0%" stop-color="var(--series)" stop-opacity="0.28"/>
<stop offset="100%" stop-color="var(--series)" stop-opacity="0.0"/>
</linearGradient></defs>
<line x1="0" y1="30" x2="560" y2="30" class="nw-grid"/>
<line x1="0" y1="74" x2="560" y2="74" class="nw-grid"/>
<line x1="0" y1="118" x2="560" y2="118" class="nw-grid"/>
<path id="nw-area" class="nw-area" d=""/>
<g id="nw-segments"></g>
<line id="nw-crosshair" x1="0" y1="6" x2="0" y2="132" class="nw-crosshair" visibility="hidden"/>
<circle id="nw-end-dot" cx="560" cy="20" r="3.8" class="nw-dot"/>
<circle id="nw-hover-dot" cx="0" cy="0" r="4.5" class="nw-dot" visibility="hidden"/>
</svg>
<div class="nw-meta num"><span id="nw-start"></span><span>实线：全覆盖 · 虚线：局部覆盖快照（零插值）</span><span id="nw-end"></span></div>
</div>
<div class="nw-empty" id="nw-empty" hidden></div>
<dl class="stats-strip num">
<div><dt>读取账户</dt><dd>__READ__<span class="currency">/ __COUNT__</span></dd></div>
<div><dt>活跃合约仓位</dt><dd>__POSITION_COUNT__<span class="currency">__POSITION_SUB__</span></dd></div>
<div><dt>币种持仓记录</dt><dd>__HOLDING_COUNT__</dd></div>
</dl>
</div>
<div class="panel">
<div class="panel-head">
<div><h2>__ALLOCATION_TITLE__</h2><span class="pill" id="alloc-unit-pill">__ALLOCATION_UNIT__</span></div>
<div class="seg-control" id="alloc-tabs" role="group" aria-label="资产分布维度">
<button class="seg-btn active" data-dim="coin" type="button">按币种</button>
<button class="seg-btn" data-dim="bucket" type="button">按位置</button>
<button class="seg-btn" data-dim="exchange" type="button">按交易所</button>
</div>
</div>
<div class="donut-layout">
<svg class="donut-svg" id="donut-svg" viewBox="0 0 136 136" aria-label="资产占比环形图"></svg>
<div class="donut-legend num" id="donut-legend"></div>
</div>
<p class="alloc-note" id="alloc-note">__ALLOCATION_NOTE__</p>
__ALLOCATION_STATIC__
__ALLOCATION_TABLE__
</div>
</section>
__WARNING__ __EXPIRED_BANNER__
<section id="accounts" class="section">
<div class="section-head">
<div class="hero-title-row"><h2>交易所账户</h2><span id="active-filter-banner" class="filter-banner" hidden><span id="active-filter-text"></span><button id="clear-account-filter" type="button" aria-label="清除账户筛选">清除</button></span></div>
<span class="muted">点击卡片联动筛选下方仓位与持仓 · 缺失不计为 0</span>
</div>
<div class="account-grid__GRID_CLS__">__CARDS__</div>
</section>
<section id="positions" class="section table-panel">
<div class="table-toolbar">
<div class="toolbar-title"><h2>合约仓位</h2><span class="pill">__POS_SUMMARY__</span>__RISK_STRIP__</div>
<div class="filters">
<label class="toggle" title="将同一账户同一标的多空双开锁仓合并为净敞口显示，点击行可展开双腿明细"><input id="hedge-netting" type="checkbox" __HEDGE_CHECKED__><span>合并同标的多空锁仓</span></label>
<select id="position-account-filter" aria-label="筛选合约账户"><option value="">全部账户</option>__OPTIONS__</select>
</div>
</div>
<div class="table-scroll"><table><thead><tr>
<th aria-sort="none"><button class="sort" data-sort="symbol">合约标的 __SORT__</button></th>
<th>账户 / 市场</th><th>方向 / 杠杆</th>
<th class="num" aria-sort="none"><button class="sort" data-sort="size">持仓数量 __SORT__</button></th>
<th class="num">标记价 / 开仓价</th>
<th class="num">强平安全边际</th>
<th class="num">保证金 / 名义价值</th>
<th class="num" aria-sort="none"><button class="sort" data-sort="pnl">未实现盈亏 __SORT__</button></th>
</tr></thead><tbody id="position-rows">__POSITIONS__</tbody></table></div>
<div id="position-empty" class="empty" __POS_EMPTY_HIDDEN__>当前已读取账户没有活跃合约持仓；未读取账户不会显示为空仓。</div>
<div class="table-footer">显示 <span id="position-filter-count">__POSITION_COUNT__</span> 条 · 仓位名义价值与未实现盈亏已体现在对应合约钱包净权益中，绝不二次加总。</div>
</section>
<section id="holdings" class="section table-panel">
<div class="table-toolbar">
<div class="toolbar-title"><h2>币种持仓</h2><span class="pill">点击行展开跨所与口径溯源</span></div>
<div class="filters">
<select id="account-filter" aria-label="筛选交易所账户"><option value="">全部账户</option>__OPTIONS__</select>
<input id="asset-filter" type="search" placeholder="搜索币种" aria-label="搜索币种">
<label class="toggle" title="将同一币种在不同交易所、现货、资金账户与理财中的持仓合并加总（自动剔除币安重复 LD 凭证）"><input id="group-assets" type="checkbox" checked><span>同名币种加总</span></label>
<label class="toggle" title="隐藏参考估值低于 __DUST_LABEL__ USDT 的小额碎币（搜索时自动显示）"><input id="hide-dust" type="checkbox" checked><span>隐藏小额 (&lt;__DUST_LABEL__)</span></label>
__LD_TOGGLE__
</div>
</div>
<div class="table-scroll"><table><thead><tr>
<th aria-sort="none"><button class="sort" data-sort="asset">资产 / 类别 __SORT__</button></th>
<th class="num" aria-sort="none"><button class="sort" data-sort="price">参考现价 __SORT__</button></th>
<th class="num" aria-sort="none"><button class="sort" data-sort="change24h">24h 涨跌 __SORT__</button></th>
<th class="num" aria-sort="none"><button class="sort" data-sort="quantity">数量 __SORT__</button></th>
<th class="num" aria-sort="none"><button class="sort" data-sort="value">估值 __SORT__</button></th>
<th class="num" aria-sort="none"><button class="sort" data-sort="weight">占比 __SORT__</button></th>
</tr></thead><tbody id="holding-rows">__HOLDINGS__</tbody></table></div>
<div id="filter-empty" class="empty" __EMPTY_HIDDEN__>没有匹配的持仓记录。未返回数量的账户不会显示为零。</div>
<div class="table-footer">显示 <span id="filter-count">__HOLDING_COUNT__</span> 条 · 钱包与理财分列展示；已有账户级钱包总览时，单币种估值仅供核对明细，不重复计入组合总资产。USDT 参考估值采用本所公开现货价格，不假设与 USD 等值。</div>
</section>
<section id="diagnostics" class="section"><details class="diagnostics"><summary>连接、权限与数据覆盖详情</summary><div>__ROWS__</div></details></section>
<footer class="bottom-note"><span>本地资产快照 · 东京时间 · 无外部资源或追踪请求</span><span>手动探测更新，尚非实时同步</span></footer>
</main></div>
<dialog id="manual-modal" class="manual-modal" aria-label="管理手动补录持仓">
<div class="modal-head"><h2>补录持仓管理（双币赢等 API 未开放资产）</h2><button type="button" class="btn btn-icon" id="manual-close" aria-label="关闭弹窗">__CLOSE__</button></div>
<div class="modal-body">
<div class="modal-list" id="manual-list"></div>
<div class="manual-form">
<label>所属账户<select id="m-account"></select></label>
<label>币种代码<input id="m-asset" type="text" placeholder="如 rGOOGL / USDT"></label>
<div class="full preset-row"><span class="modal-msg">常用：</span><button type="button" class="preset-chip" data-preset="rGOOGL">rGOOGL</button><button type="button" class="preset-chip" data-preset="rGOOG">rGOOG</button><button type="button" class="preset-chip" data-preset="rNVDA">rNVDA</button><button type="button" class="preset-chip" data-preset="USDT">USDT</button><span class="modal-msg">Bitget 美股代币以 r 开头，如 rGOOGL</span></div>
<label>在途数量<input id="m-amount" type="text" inputmode="decimal" placeholder="如 10.5"></label>
<label>备注标签<input id="m-label" type="text" value="双币赢理财"></label>
<label>到期交割时间（可选 · 东京时区，到期自动停计防重计）<input id="m-settles" type="datetime-local"></label>
<label>目标行权价（可选，仅记录备忘）<input id="m-strike" type="text" inputmode="decimal" placeholder="如 285.0"></label>
<div class="full"><button type="button" class="btn" id="manual-add-btn">__PLUS__<span>暂存并继续录入一条</span></button></div>
</div>
</div>
<div class="modal-foot"><span class="modal-msg" id="manual-msg"></span><div class="topbar-actions"><button type="button" class="btn" id="manual-cancel">取消</button><button type="button" class="btn btn-primary" id="manual-save-btn">保存并刷新看板</button></div></div>
</dialog>
<script>__SCRIPT__</script></body></html>"""


def icon(paths: str) -> str:
    return (
        '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" '
        'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{paths}</svg>'
    )


ICONS = {
    "logo": icon('<path d="M4 19V9h4v10M10 19V4h4v15M16 19v-7h4v7"/>'),
    "overview": icon(
        '<rect x="3" y="3" width="7" height="7" rx="1"/>'
        '<rect x="14" y="3" width="7" height="7" rx="1"/>'
        '<rect x="3" y="14" width="7" height="7" rx="1"/>'
        '<rect x="14" y="14" width="7" height="7" rx="1"/>'
    ),
    "accounts": icon(
        '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h3"/>'
    ),
    "positions": icon('<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>'),
    "holdings": icon('<path d="M4 6h16M4 12h16M4 18h16"/>'),
    "diagnostics": icon('<path d="M8 8l-4 4 4 4M16 8l4 4-4 4M14 4l-4 16"/>'),
    "refresh": icon(
        '<path d="M20 7v5h-5M4 17v-5h5M5 8a8 8 0 0 1 13-3l2 2M19 16A8 8 0 0 1 6 19l-2-2"/>'
    ),
    "sort": icon('<path d="M8 5v14M5 8l3-3 3 3M16 19V5M13 16l3 3 3-3"/>'),
    "good": icon('<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>'),
    "warn": icon('<path d="M12 3L2 21h20L12 3zM12 9v5M12 17h.01"/>'),
    "eye": icon(
        '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>'
    ),
    "eye_off": icon(
        '<path d="M3 3l18 18M10.6 10.6a2 2 0 0 0 2.8 2.8M9.9 4.2A10 10 0 0 1 12 4c6.5 0 10 8 10 8a17 17 0 0 1-3.2 4.3M6.2 6.2A17 17 0 0 0 2 12s3.5 8 10 8a9.8 9.8 0 0 0 5.3-1.6"/>'
    ),
    "sun": icon(
        '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'
    ),
    "moon": icon('<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>'),
    "info": icon('<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>'),
    "chevron": icon('<path d="M9 6l6 6-6 6"/>'),
    "plus": icon('<path d="M12 5v14M5 12h14"/>'),
    "close": icon('<path d="M6 6l12 12M18 6L6 18"/>'),
    "clock": icon('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'),
}
