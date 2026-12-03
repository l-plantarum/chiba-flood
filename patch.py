# -*- coding: utf-8 -*-
"""公開中の「隠れた水害リスク図」に、国の公的ハザードマップの重畳と
   「水がたまる窪地を横切る道路」を足す。仕様_公的ハザードマップの重畳_20261203.md に従う。
   既存のレイヤ・色・数値は一切変えない。"""
import io, json, sys, re

CITY = {'sakura':('12212','佐倉市'), 'yachiyo':('12221','八千代市'),
        'ichihara':('12219','市原市'), 'isumi':('12238','いすみ市')}
SRC = '/mnt/user-data/uploads/千葉水害/{}_hidden_flood_risk.html'
DST = '/mnt/user-data/outputs/chiba-flood_20261203/{}_hidden_flood_risk.html'
PREF = '12'   # 千葉県

JS = '''
// ── ここから 2026-12-03 追加：公的ハザードマップの重畳と、窪地を横切る道路 ──
map.createPane('hz');  map.getPane('hz').style.zIndex = 250;   // 弊社の面より下
map.createPane('rd');  map.getPane('rd').style.zIndex = 620;   // 川より上
const HZATTR = '出典：<a href="https://disaportal.gsi.go.jp/" target="_blank" rel="noopener">'
             + 'ハザードマップポータルサイト</a>（国土交通省）';
const DP = 'https://disaportaldata.gsi.go.jp/raster/';
const HZ = {
  flood : L.tileLayer(DP + '01_flood_l2_shinsuishin_data/{z}/{x}/{y}.png',
          {maxZoom:18, maxNativeZoom:17, minZoom:2, opacity:.72, pane:'hz', attribution:HZATTR}),
  floodp: L.tileLayer(DP + '01_flood_l2_shinsuishin_pref_data/%PREF%/{z}/{x}/{y}.png',
          {maxZoom:18, maxNativeZoom:17, minZoom:2, opacity:.72, pane:'hz', attribution:HZATTR}),
  naisui: L.tileLayer(DP + '02_naisui_data/{z}/{x}/{y}.png',
          {maxZoom:18, maxNativeZoom:17, minZoom:2, opacity:.72, pane:'hz', attribution:HZATTR}),
  keizo : L.tileLayer(DP + '01_flood_l2_keizoku_data/{z}/{x}/{y}.png',
          {maxZoom:18, maxNativeZoom:17, minZoom:2, opacity:.72, pane:'hz', attribution:HZATTR}),
};
const RDW = {'3':'#b5651d','5':'#b5651d','1':'#b5651d','2':'#b5651d','不':'#b5651d'};
const ROAD = L.layerGroup([], {pane:'rd'});
const RDL = [];
for (const r of RD) {
  const w = (r.t==='5'||r.t==='1') ? 1.0 : 0.6;   // 幅員が広い系統を少し太く
  const pl = L.polyline(r.c.map(p => [p[1], p[0]]), {pane:'rd', color:'#c44d0a', weight:w, opacity:.9});
  pl._w = w; RDL.push(pl); ROAD.addLayer(pl);
}
function rdWeight() {                     // 引いたときに潰れないよう、ズームで太さを変える
  const z = map.getZoom(), k = Math.max(1, Math.pow(2, (z - 12) * 0.5));
  for (const pl of RDL) pl.setStyle({weight: Math.min(4.5, pl._w * k)});
}
map.on('zoomend', rdWeight); rdWeight();
function syncHZ() {
  document.querySelectorAll('input[data-h]').forEach(e => {
    const L_ = (e.dataset.h === 'road') ? ROAD : HZ[e.dataset.h];
    if (!L_) return;
    if (e.checked && !map.hasLayer(L_)) L_.addTo(map);
    if (!e.checked && map.hasLayer(L_)) map.removeLayer(L_);
  });
}
document.querySelectorAll('input[data-h]').forEach(e => e.addEventListener('change', syncHZ));
syncHZ();
// ── ここまで ──
'''

PANEL = '''
  <h2>国・県が公表している区域（重ねて表示）</h2>
      <label class="row">
        <input type="checkbox" data-h="flood" checked>
        <span class="one" style="background:#ffd8c0;border-color:#e08b5a"></span>
        <span class="tx"><b>洪水 想定最大規模（国管理河川）</b><i>国土交通省 ハザードマップポータル</i></span>
      </label>
      <label class="row">
        <input type="checkbox" data-h="floodp" checked>
        <span class="one" style="background:#ffd8c0;border-color:#e08b5a"></span>
        <span class="tx"><b>洪水 想定最大規模（県管理河川）</b><i>千葉県。国管理分とは別のデータで、両方ないと沿川が空白に見えます</i></span>
      </label>
      <label class="row">
        <input type="checkbox" data-h="naisui" checked>
        <span class="one" style="background:#cfe0f5;border-color:#6b93c8"></span>
        <span class="tx"><b>内水（雨水出水）浸水想定区域</b><i>市町村が作成。公開を許可した市町村の分だけが配信されています</i></span>
      </label>
      <label class="row">
        <input type="checkbox" data-h="keizo">
        <span class="one" style="background:#e5d4ef;border-color:#9b7bb5"></span>
        <span class="tx"><b>浸水継続時間（想定最大規模）</b><i>水が引くまでの時間</i></span>
      </label>

%WARN%
  <h2>弊社の地形解析（続き）</h2>
      <label class="row">
        <input type="checkbox" data-h="road" checked>
        <span class="ln" style="border-top:3px solid #c44d0a"></span>
        <span class="tx"><b>水がたまる窪地を横切る道路</b><i>%RDKM% km。地形から機械的に求めたもので、<b>冠水の予測ではありません</b>。
          アンダーパスは標高データに写らないため出てきません</i></span>
      </label>
'''

WARN = '''
  <div class="note" style="border-top:2px solid #c0202a">
    <p><b>国の区域が塗られている場所は、国・県が危険としている場所です。
       弊社の窪地がなくても、安全ではありません。</b></p>
    <p><b>逆に、国の色が付いていない場所も安全とは限りません。</b>
       国のデータは配信を許可した都道府県・市町村の分だけで、未公表の区域があります。
       洪水は「一部の都道府県のデータ配信のみ」、内水は「オープンデータ化を許可する市町村のデータのみ」と
       国が明記しています。</p>
    <p>国の区域は<b>出典：「ハザードマップポータルサイト」</b>（国土交通省）をそのまま重ねて表示しています。
       弊社が加工したものではありません。<b>宅地建物取引業者が重要事項説明をする際には利用できません。</b></p>
  </div>
'''


HANDOFF = True   # 文脈1（国交省向けの内水の目安）＝SINKのみ。谷底（HAND）を外す。谷筋は残す。

def drop_hand(s, jp, rdkm):
    import re
    # ① レイヤ行（谷底）を削除
    s2 = re.sub(r'\s*<label class="row">\s*<input type="checkbox" data-k="valley"[^>]*>.*?</label>',
                '', s, count=1, flags=re.S)
    assert s2 != s, '谷底のレイヤ行が見つからない'
    s = s2
    # ② ORDER から valley を外す（復号も読み込みもしない）
    s2 = re.sub(r'(const ORDER\s*=\s*\[)"valley",\s*', r'\1', s, count=1)
    assert s2 != s, 'ORDER に valley が無い'
    s = s2
    # ③ 埋め込みPNGと配色の定義を削除（容量を戻す）
    s2 = re.sub(r'\s*"valley":\s*"data:image/png;base64,[^"]*",?', '', s, count=1)
    assert s2 != s, 'IMG の valley が無い'
    s = s2
    s = re.sub(r'\s*"valley":\s*\{color:\[[^\]]*\],\s*alpha:[^}]*\},?', '', s, count=1)
    # ④ KPI の2枚目を差し替え
    s2 = re.sub(r'<div><b>[\d,]+ ha</b><span>谷底（HAND 0\.5m以下）<br>市域の[\d.]+%</span></div>',
                f'<div><b>{rdkm} km</b><span>水がたまる窪地を<br>横切る道路</span></div>', s, count=1)
    assert s2 != s, 'KPI の谷底が見つからない'
    s = s2
    # ⑤ 副題
    s = s.replace('求めた閉塞凹地と谷底／', '求めた閉塞凹地／', 1)
    # ⑥ 注記の「谷底」の段落を削除
    s2 = re.sub(r'\s*<p><b>谷底</b>：谷筋からの比高（HAND）が.*?</p>', '', s, count=1, flags=re.S)
    assert s2 != s, '注記の谷底が見つからない'
    s = s2
    # ⑦ しきい値の説明から HAND を外す
    s = s.replace('湛水深0.2m・HAND 0.5m・集水面積50haの3つは', '湛水深0.2m・集水面積50haの2つは', 1)
    # ⑧ 外した理由を注記に足す
    s = s.replace('<p><b>河川</b>：国土数値情報W05。',
        '<p><b>谷底（HAND）を外しました。</b>第四版まで載せていた「谷底（最寄りの谷筋との比高0.5m以下）」は、'
        '本図の対象である<b>内水の器（閉塞凹地）とは別の指標</b>で、川の氾濫（外水）の目安に近いものでした。'
        '<b>外水のリスクは、国・県が公表している浸水想定区域に委ねます</b>（上の「国・県が公表している区域」）。'
        '谷筋（集水面積50ha以上）は、河川台帳にない流路を示すものなので残しています。</p>\n'
        '      <p><b>河川</b>：国土数値情報W05。', 1)
    return s

def build(slug):
    code, jp = CITY[slug]
    s = io.open(SRC.format(slug), encoding='utf-8').read()
    rd = io.open(f'road_{code}.json', encoding='utf-8').read()
    km = sum(1 for _ in json.loads(rd))
    import math
    # 延長は元データから
    src = json.load(open(f'/mnt/user-data/outputs/千葉4市_5m_20261203/道路_閉塞凹地にかかる区間_{code}_20261203.geojson'))
    L = sum(f['properties']['延長_m'] for f in src['features']) / 1000

    anchor = 'map.setMaxBounds('
    i = s.index(anchor); j = s.index('\n', s.index(';', i))
    js = ('\nconst RD = ' + rd + ';\n') + JS.replace('%PREF%', PREF)
    s = s[:j+1] + js + s[j+1:]

    k = s.index('<div class="op">')
    s = s[:k] + PANEL.replace('%RDKM%', f'{L:,.0f}').replace('%WARN%', WARN) + '\n  ' + s[k:]

    s = drop_hand(s, jp, f'{L:,.0f}')

    out = DST.format(slug)
    io.open(out, 'w', encoding='utf-8').write(s)
    print(f'{jp:<6} {len(s)/1e6:5.2f} MB （元 {len(io.open(SRC.format(slug),encoding="utf-8").read())/1e6:5.2f} MB）'
          f'  道路 {km:,}本 {L:,.1f} km')

import os
os.makedirs('/mnt/user-data/outputs/chiba-flood_20261203', exist_ok=True)
for sl in CITY: build(sl)
