import React, { useEffect, useMemo, useState } from 'react';
import Layout from '@theme/Layout';
import useBaseUrl from '@docusaurus/useBaseUrl';

const PAGE_SIZE = 36;
const IMG_CACHE_BUST = '?v=20261229x';

function formatWeaponTitle(m) {
  const k = String(m.key || '').trim();
  if (/^\d+$/.test(k) || (k.length <= 2 && m.mp)) {
    return `${m.mp} · ${k}`;
  }
  return k;
}

const RIG_TABS = [
  {
    id: 'humanoid',
    code: 'SK-HUM',
    label: 'SK-HUM · Tactical Humanoid / 戰術人形',
    topos: ['58af5046df83', '39f9e1d18671', '4266b481c51a', '1b6dd6c84bf0', '537c8a930d31', 'd3389cdc26c6', 'e7ac406e280d'],
    cats: [
      '01_female',
      '04_fantasy_humanoid',
      '05_northern_western_europe',
      '06_southern_mediterranean',
      '07_eastern_slavic',
      '08_middle_eastern_islamic',
      '09_east_asian',
      '10_mesoamerican',
      '11_other_shared',
      '14_curated_classified',
    ],
  },
  {
    id: 'mount',
    code: 'SK-MNT',
    label: 'SK-MNT · Tactical Mount / 戰術坐騎',
    topos: ['2dc55ee33136', '879b936e549d', '34fdacd9a91c', '005203d9bf9e', 'b680dc30a438', '0c74f46d5923', 'b0e86cf4ce32'],
    cats: ['02_mounts'],
  },
  {
    id: 'fantasy_nonhuman',
    code: 'SK-NON',
    label: 'SK-NON · Tactical Non-Human / 戰術奇幻非人',
    topos: ['72ce5df4512e', 'c16a4bdd30c6', '2c892a860554'],
    cats: ['03_fantasy_nonhuman'],
  },
  {
    id: 'siege',
    code: 'SK-SGE',
    label: 'SK-SGE · Tactical Siege / 戰術攻城器具',
    topos: ['142808a09497', 'd856ab2bc047', '77eeff9629a8', '58af5046df83'],
    cats: ['12_siege_engines'],
  },
  { id: 'weapons', code: 'SK-WEP', label: 'SK-WEP · Weapons & Shields / 武器與盾牌', topos: [], cats: ['13_weapons_shields'] },
  {
    id: 'stratmap',
    code: 'SK-STR',
    label: 'SK-STR · Stratmap / 戰略地圖專用',
    topos: ['2d59b6c276c9', 'da338ef4d2ff'],
    cats: ['15_stratmap'],
  },
];

const WEAPON_SUBCATS = [
  { id: '', label: 'All Types / 全部武器種類' },
  { id: 'shield', label: '盾牌 / Shield' },
  { id: 'sword_1h', label: '單手劍 / 1H Sword' },
  { id: 'axe_1h', label: '單手斧 / 1H Axe' },
  { id: 'mace_1h', label: '單手錘 / 1H Mace' },
  { id: 'dagger', label: '匕首 / Dagger' },
  { id: 'spear', label: '長矛 / Spear' },
  { id: 'lance', label: '騎槍 / Lance' },
  { id: 'polearm', label: '長柄 / Polearm' },
  { id: 'two_hand', label: '雙手武器 / 2H Weapon' },
  { id: 'bow', label: '弓 / Bow' },
  { id: 'crossbow', label: '弩 / Crossbow' },
  { id: 'firearm', label: '火器 / Firearm' },
  { id: 'banner', label: '旗幟 / Banner' },
  { id: 'ammo_quiver', label: '箭袋與彈藥 / Quiver & Ammo' },
  { id: 'scabbard_holster', label: '劍鞘刀鞘與槍套 / Scabbard & Holster' },
  { id: 'stirrup_tack', label: '馬鐙與騎具 / Stirrup & Tack' },
  { id: 'artillery', label: '砲具 / Artillery' },
  { id: 'equipment', label: '其他裝備 / Equipment' },
];

const WEAPON_ITEM_TYPE_LABELS = Object.fromEntries(
  WEAPON_SUBCATS.filter((w) => w.id).map((w) => [w.id, w.label])
);

const FACTION_CULTURE_GROUPS = [
  {
    id: 'n_eu',
    label: '北歐 / Northern Europe',
    factions: ['denmark', 'norway', 'sweden', 'normans', 'kalmar_union', 'svea'],
  },
  {
    id: 'brit',
    label: '不列顛與愛爾蘭 / British Isles',
    factions: ['england', 'scotland', 'ireland', 'wales', 'barons'],
  },
  {
    id: 'w_eu',
    label: '西歐 / Western Europe',
    factions: ['france', 'flanders', 'brabant', 'burgundy'],
  },
  {
    id: 'c_eu',
    label: '中歐 / Central Europe',
    factions: ['hre', 'austria', 'bavaria', 'lower_bavaria', 'brandenburg', 'cologne', 'mainz', 'palatinate', 'saxony', 'bohemia', 'switzerland', 'teutonic_order', 'teutons', 'prussia', 'bayreuth', 'trier', 'wurttemberg', 'cehia', 'holy_roman_empire', 'saxons'],
  },
  {
    id: 'iberia',
    label: '伊比利 / Iberia',
    factions: ['spain', 'castile', 'aragon', 'portugal', 'new_spain', 'granada'],
  },
  {
    id: 'italy',
    label: '義大利 / Italy',
    factions: ['milan', 'venice', 'genoa', 'florence', 'ferrara', 'sicily', 'trinacria', 'naples', 'malta', 'papal_states', 'repven', 'pisa', 'savoy'],
  },
  {
    id: 'balkans',
    label: '拜占庭與巴爾幹 / Byzantium & Balkans',
    factions: ['byzantium', 'epirus', 'kantakouzenos', 'achaia', 'athens', 'albania', 'bosnia', 'serbia', 'shadow_serbia', 'wallachia', 'moldova', 'siebenbuergen', 'bulgaria', 'croatia', 'ragusa'],
  },
  {
    id: 'crusader',
    label: '十字軍國家 / Crusader States',
    factions: ['antioch', 'jerusalem', 'hospitallers', 'templars', 'knights_templar', 'crusaders', 'rhodes', 'elo'],
  },
  {
    id: 'e_eu',
    label: '東歐與斯拉夫 / Eastern Europe & Slavic',
    factions: ['russia', 'novgorod', 'kievan_rus', 'kiev', 'galich', 'polock', 'poland', 'masovia', 'lithuania', 'lit', 'hungary', 'vladimir', 'muscovy', 'galicia'],
  },
  {
    id: 'caucasus',
    label: '高加索 / Caucasus',
    factions: ['georgia', 'armenia'],
  },
  {
    id: 'steppe',
    label: '草原 / Steppe',
    factions: ['cumans', 'mongols', 'timurids', 'timu', 'tatars', 'zhungeer'],
  },
  {
    id: 'anatolia',
    label: '土耳其 / Anatolian Turkic',
    factions: ['turks', 'seljuks', 'rum', 'ottomans', 'ottoman', 'osmanen', 'aydin', 'candar', 'karaman'],
  },
  {
    id: 'levant_persia',
    label: '中東與波斯 / Middle East & Persia',
    factions: ['khwarezm', 'kwarezm', 'persia', 'safavids', 'abbasids', 'abbasid', 'hedjaz', 'emirs', 'yemen', 'zenghids', 'zengid'],
  },
  {
    id: 'egypt_na',
    label: '埃及與北非 / Egypt & North Africa',
    factions: ['moors', 'egypt', 'ayyubids', 'fatimids', 'mamluks', 'algiers', 'morocco', 'tunisia'],
  },
  {
    id: 'africa',
    label: '撒哈拉以南非洲 / Sub-Saharan Africa',
    factions: ['ethiopia', 'zimbabwe'],
  },
  {
    id: 'e_asia',
    label: '東亞 / East Asia',
    factions: ['tang', 'song', 'ming', 'qing', 'silla', 'tibet', 'japan', 'koryo', 'joseon', 'jin', 'xia', 'xixia', 'liao', 'xiliao', 'daxi', 'shun', 'wu', 'yuan', 'manchu', 'hanhunb', 'hanhune'],
  },
  {
    id: 'amer',
    label: '美洲 / Mesoamerica',
    factions: ['aztecs', 'mayans', 'apachean', 'chichimeca', 'tlaxcalans', 'tarascans', 'inca'],
  },
  {
    id: 'fantasy',
    label: '奇幻 / Fantasy',
    factions: ['darknut', 'deku', 'fairy', 'gerudo', 'herooftime', 'hylian', 'ikana', 'kokiri', 'labrynna', 'lanayru', 'lizalfos', 'majora', 'moblin', 'ordona', 'sheikah', 'stalfos', 'subrosian', 'twili', 'wizzrobe', 'zanti', 'zora'],
  },
  {
    id: 'generic',
    label: '傭兵與叛軍 / Mercenaries & Rebels',
    factions: ['merc', 'slave', 'all'],
  },
];

const SK_DISPLAY_LABELS = {
  'SK-01': 'SK-01 · 標準人形基準',
  'SK-05': 'SK-01 (+弩輔助節點 / 原SK-05)',
  'SK-07': 'SK-01 (+弓弦動態 / 原SK-07)',
  'SK-08': 'SK-01 (+騎射弩絞盤 / 原SK-08)',
  'SK-21': 'SK-01 (+步戰弩絞盤 / 原SK-21)',
  'SK-15': 'SK-01 (+EB弓弦 / 原SK-15)',
  'SK-19': 'SK-01 (+EB投石索 / 原SK-19)',
  'SK-22': 'SK-01 (+投石索 / 原SK-22)',
  'SK-27': 'SK-01 (+EB軍團兵 / 原SK-27)',
  'SK-41': 'SK-01 (+騎槍擴充 / 原SK-41)',
};

const FACTION_TO_GROUP = {};
FACTION_CULTURE_GROUPS.forEach((g) => {
  g.factions.forEach((f) => {
    FACTION_TO_GROUP[f] = g.label;
  });
});

function inferMountSpecies(m) {
  const k = String(m.key || '').toLowerCase();
  const mp = String(m.mp || '').toLowerCase();
  const sk = (m.skels || []).join(' ').toLowerCase();
  const t = `${k} ${mp} ${sk}`;
  if (/chariot/.test(t)) return 'chariot';
  if (/deer|stag|elk|moose|reindeer|valinor\/wild/.test(t)) return 'deer';
  if (/bear/.test(t)) return 'bear';
  if (/lynel|devoured/.test(t)) return 'fantasy_other';
  if (/elephant|oliphant|mumak|mammoth|dodongo|mastodon/.test(t)) return 'elephant';
  if (/camel|dromedary/.test(t)) return 'camel';
  if (/spider|gohma|beetle|scorpion|moldarach|moldorm|battlecrab|orhat/.test(t)) return 'spider_insect';
  if (/octo|broodmother/.test(t)) return 'octo';
  if (/boar|bull|goat/.test(t)) return 'boar_bull_goat';
  if (/wolf|hound/.test(t)) return 'wolf_hound';
  if (/loftwing|griffon|gryphon/.test(t)) return 'flying';
  if (/horse|pony|steed|charger|destrier|palfrey|courser|cavalry|stallion|mare|epona|barded|mailed_h|equus|cav_|kon_/.test(t)) return 'horse';
  return 'fantasy_other';
}

function inferEntityType(m, catId) {
  if (m.entity_type === 'female' || m.entity_type === 'male' || m.entity_type === 'nonhuman') return m.entity_type;
  const labels = m.labels || [];
  if (catId === '01_female' || m.source_cat === '01_female' || labels.includes('female')) return 'female';
  if (catId === '03_fantasy_nonhuman' || m.source_cat === '03_fantasy_nonhuman' || catId === '02_mounts' || m.source_cat === '02_mounts') return 'nonhuman';
  return 'male';
}

function CopyBtn({ label, value }) {
  const [copied, setCopied] = useState(false);
  if (!value) return null;
  const onCopy = () => {
    navigator.clipboard?.writeText(value);
    setCopied(true);
    setTimeout(() => setCopied(false), 1200);
  };
  return (
    <button type="button" className="codex-copy-btn" onClick={onCopy} title={value}>
      {copied ? `Copied ${label}!` : `${label}: ${value.length > 16 ? value.slice(0, 12) + '…' : value}`}
    </button>
  );
}

export default function CodexPage() {
  const manifestUrl = useBaseUrl('/data/manifest.json');
  const animUrl = useBaseUrl('/data/animations_codex.json');
  const orphanUrl = useBaseUrl('/data/orphan_animations.json');
  const topoUrl = useBaseUrl('/data/skeleton_topologies.json');
  const catTopoUrl = useBaseUrl('/data/codex_topo_index.json');
  const bodyClustersUrl = useBaseUrl('/data/body_clusters.json');
  const weapons8ViewUrl = useBaseUrl('/data/weapons_8view_index.json');
  const weaponItemTypesUrl = useBaseUrl('/data/weapon_item_types.json');
  const weaponFamiliesUrl = useBaseUrl('/data/weapon_families.json');
  const weaponsDualModeUrl = useBaseUrl('/data/weapons_dual_mode_index.json');
  const mountFamiliesUrl = useBaseUrl('/data/mount_families.json');
  const dataPrefix = useBaseUrl('/data/');
  const imgPrefix = useBaseUrl('/images/');

  const [manifest, setManifest] = useState([]);
  const [rig, setRig] = useState('humanoid');
  const [mode, setMode] = useState('model'); // 'model' | 'anim'
  const [cat, setCat] = useState('01_female');
  const [weaponSub, setWeaponSub] = useState('');
  const [animStyle, setAnimStyle] = useState('');
  const [topoFilter, setTopoFilter] = useState('');
  const [showOrphans, setShowOrphans] = useState(false);

  const [meshes, setMeshes] = useState([]);
  const [animSets, setAnimSets] = useState([]);
  const [orphanAnims, setOrphanAnims] = useState([]);
  const [topologies, setTopologies] = useState([]);
  const [catTopoIndex, setCatTopoIndex] = useState({});
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState('');
  const [modFilter, setModFilter] = useState('');
  const [entityFilter, setEntityFilter] = useState('');
  const [roleFilter, setRoleFilter] = useState(''); // '' | 'female' | 'male' | 'nonhuman'
  const [factionFilter, setFactionFilter] = useState('');
  const [eduFactionFilter, setEduFactionFilter] = useState('');
  const [labelFilter, setLabelFilter] = useState('');
  const [eraFilter, setEraFilter] = useState('');
  const [cultureFilter, setCultureFilter] = useState('');
  const [armourFilter, setArmourFilter] = useState('');
  const [curatedFilter, setCuratedFilter] = useState(''); // '' | 'curated' | 'uncurated'
  const [bodyClusters, setBodyClusters] = useState({});
  const [weapons8ViewMap, setWeapons8ViewMap] = useState({});
  const [weaponItemTypeMap, setWeaponItemTypeMap] = useState({});
  const [weaponFamilies, setWeaponFamilies] = useState([]);
  const [weaponDualModeMap, setWeaponDualModeMap] = useState({});
  const [mountFamilies, setMountFamilies] = useState([]);
  const [selectedVariantM8, setSelectedVariantM8] = useState('');
  const [weaponPose, setWeaponPose] = useState('idle');
  const [weaponModeView, setWeaponModeView] = useState('foot');
  const [foldSameBody, setFoldSameBody] = useState(true);
  const [page, setPage] = useState(1);
  const [selectedMesh, setSelectedMesh] = useState(null);
  const [selectedHeadKey, setSelectedHeadKey] = useState('');
  const [zoomImg, setZoomImg] = useState(null);
  const [zoomLevel, setZoomLevel] = useState(2);

  useEffect(() => {
    if (!zoomImg) return;
    const onKey = (e) => {
      if (e.key === 'Escape') setZoomImg(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [zoomImg]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const c = params.get('cat');
    const q = params.get('q');
    const m = params.get('mode');
    if (c) {
      setCat(c);
      const foundRig = RIG_TABS.find((rt) => rt.cats.includes(c));
      if (foundRig) setRig(foundRig.id);
    }
    if (q) setQuery(q);
    if (m === 'anim') setMode('anim');

    const v = '?v=20261229s';
    fetch(manifestUrl + v)
      .then((r) => r.json())
      .then(setManifest)
      .catch(() => {});
    fetch(animUrl + v)
      .then((r) => r.json())
      .then(setAnimSets)
      .catch(() => {});
    fetch(orphanUrl + v)
      .then((r) => r.json())
      .then(setOrphanAnims)
      .catch(() => {});
    fetch(topoUrl + v)
      .then((r) => r.json())
      .then(setTopologies)
      .catch(() => {});
    fetch(catTopoUrl + v)
      .then((r) => r.json())
      .then(setCatTopoIndex)
      .catch(() => {});
    fetch(bodyClustersUrl + v)
      .then((r) => r.json())
      .then(setBodyClusters)
      .catch(() => {});
    fetch(weapons8ViewUrl + v)
      .then((r) => r.json())
      .then((doc) => {
        const m = {};
        (doc?.entries || []).forEach((e) => { m[e.m8] = e; });
        setWeapons8ViewMap(m);
      })
      .catch(() => {});
    fetch(weaponItemTypesUrl + v)
      .then((r) => r.json())
      .then((doc) => {
        const m = {};
        (doc?.entries || []).forEach((e) => { m[e.m8] = e; });
        setWeaponItemTypeMap(m);
      })
      .catch(() => {});
    fetch(weaponFamiliesUrl + v)
      .then((r) => r.json())
      .then((doc) => setWeaponFamilies(doc?.families || []))
      .catch(() => {});
    fetch(weaponsDualModeUrl + v)
      .then((r) => r.json())
      .then((doc) => setWeaponDualModeMap(doc?.entries || {}))
      .catch(() => {});
    fetch(mountFamiliesUrl + v)
      .then((r) => r.json())
      .then((doc) => setMountFamilies(doc?.families || []))
      .catch(() => {});
  }, [manifestUrl, animUrl, orphanUrl, topoUrl, catTopoUrl, bodyClustersUrl, weapons8ViewUrl, weaponItemTypesUrl, weaponFamiliesUrl, weaponsDualModeUrl, mountFamiliesUrl]);

  useEffect(() => {
    if (mode !== 'model') return;
    let active = true;
    setLoading(true);
    setMeshes([]);
    setPage(1);
    setModFilter('');
    setEntityFilter('');
    setRoleFilter('');
    setFactionFilter('');
    setEduFactionFilter('');
    setLabelFilter('');
    setEraFilter('');
    setCultureFilter('');
    setArmourFilter('');
    fetch(`${dataPrefix}rigs/${rig}.json?v=20261229s`)
      .then((r) => r.json())
      .then((data) => {
        if (!active) return;
        setMeshes(data);
        setLoading(false);
        const params = new URLSearchParams(window.location.search);
        const m8 = params.get('mesh');
        const code = params.get('code');
        if (m8) {
          const found = data.find((m) => m.m8 === m8);
          if (found) setSelectedMesh(found);
        } else if (code) {
          const found = data.find((m) => m.skins.some((s) => s.code.toLowerCase() === code.toLowerCase()));
          if (found) setSelectedMesh(found);
        }
      })
      .catch(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [rig, mode, dataPrefix]);

  const activeRigObj = RIG_TABS.find((rt) => rt.id === rig) || RIG_TABS[0];

  const rigAvailableTopos = useMemo(() => {
    const counts = {};
    if (mode === 'model') {
      activeRigObj.cats.forEach((cid) => {
        const cmap = catTopoIndex[cid] || {};
        Object.entries(cmap).forEach(([tsha, cnt]) => {
          counts[tsha] = (counts[tsha] || 0) + cnt;
        });
      });
    } else {
      const rigTopos = new Set(activeRigObj.topos || []);
      animSets.forEach((a) => {
        if (!a.topo_sha256) return;
        if (rigTopos.has(a.topo_sha256) || a.rig === rig) {
          counts[a.topo_sha256] = (counts[a.topo_sha256] || 0) + 1;
        }
      });
    }
    return Object.entries(counts)
      .sort((a, b) => b[1] - a[1])
      .map(([tsha, count]) => {
        const t = topologies.find((x) => x.topo_sha256 === tsha);
        return { tsha, count, t };
      });
  }, [mode, activeRigObj, rig, catTopoIndex, animSets, topologies]);

  const rigManifestCats = useMemo(() => {
    const map = Object.fromEntries(manifest.map((x) => [x.id, x]));
    return activeRigObj.cats
      .map((cid) => {
        const base = map[cid];
        if (!base) return null;
        if (!topoFilter) return base;
        const cnt = (catTopoIndex[cid] && catTopoIndex[cid][topoFilter]) || 0;
        return cnt > 0 ? { ...base, meshes: cnt } : null;
      })
      .filter(Boolean);
  }, [manifest, activeRigObj, topoFilter, catTopoIndex]);

  const selectTopo = (tsha) => {
    setTopoFilter(tsha);
    setPage(1);
    if (mode === 'model' && tsha) {
      const curCnt = (catTopoIndex[cat] && catTopoIndex[cat][tsha]) || 0;
      if (curCnt === 0) {
        const firstNonEmpty = activeRigObj.cats.find((cid) => ((catTopoIndex[cid] && catTopoIndex[cid][tsha]) || 0) > 0);
        if (firstNonEmpty) setCat(firstNonEmpty);
      }
    }
  };

  const selectRig = (rigId) => {
    setRig(rigId);
    setSelectedMesh(null);
    setWeaponSub('');
    setEntityFilter('');
    setRoleFilter('');
    setFactionFilter('');
    setEduFactionFilter('');
    setModFilter('');
    setAnimStyle('');
    setTopoFilter('');
    setShowOrphans(false);
    setPage(1);
    if (rigId === 'stratmap' || rigId === 'weapons') {
      setMode('model');
    }
    const rt = RIG_TABS.find((x) => x.id === rigId);
    if (rt && rt.cats.length > 0) {
      setCat(rt.cats[0]);
    }
  };

  const skelNameToTopo = useMemo(() => {
    const map = {};
    [...animSets, ...orphanAnims].forEach((a) => {
      if (a.topo_sha256) {
        const info = { sk_code: a.sk_code, topo_sha256: a.topo_sha256, bone_count: a.bone_count };
        map[a.name.toLowerCase()] = info;
        (a.variants || []).forEach((v) => {
          map[v.toLowerCase()] = info;
        });
      }
    });
    return map;
  }, [animSets, orphanAnims]);

  const availableMods = useMemo(() => {
    const s = new Set();
    meshes.forEach((m) => m.skins.forEach((sk) => s.add(sk.mod)));
    return Array.from(s).sort();
  }, [meshes]);

  const availableFactionGroups = useMemo(() => {
    const s = new Set();
    meshes.forEach((m) =>
      m.skins.forEach((sk) => {
        if (!sk.fac) return;
        if (modFilter && sk.mod !== modFilter) return;
        s.add(String(sk.fac).toLowerCase());
      })
    );
    const grouped = {};
    Array.from(s)
      .sort()
      .forEach((fac) => {
        const baseFac = fac.replace(/_shadow$/, '');
        const gLabel = FACTION_TO_GROUP[fac] || FACTION_TO_GROUP[baseFac] || '其他與奇幻 / Fantasy & Other';
        if (!grouped[gLabel]) grouped[gLabel] = [];
        grouped[gLabel].push(fac);
      });
    const order = [...FACTION_CULTURE_GROUPS.map((g) => g.label), '其他與奇幻 / Fantasy & Other'];
    return order.filter((lbl) => grouped[lbl]?.length).map((lbl) => ({ label: lbl, factions: grouped[lbl] }));
  }, [meshes, modFilter]);

  const availableEduFactionGroups = useMemo(() => {
    const s = new Set();
    meshes.forEach((m) => {
      if (modFilter && !m.skins.some((sk) => sk.mod === modFilter)) return;
      (m.edu_factions || []).forEach((fac) => fac && s.add(String(fac).toLowerCase()));
    });
    const grouped = {};
    Array.from(s)
      .sort()
      .forEach((fac) => {
        const baseFac = fac.replace(/_shadow$/, '');
        const gLabel = FACTION_TO_GROUP[fac] || FACTION_TO_GROUP[baseFac] || '其他與奇幻 / Fantasy & Other';
        if (!grouped[gLabel]) grouped[gLabel] = [];
        grouped[gLabel].push(fac);
      });
    const order = [...FACTION_CULTURE_GROUPS.map((g) => g.label), '其他與奇幻 / Fantasy & Other'];
    return order.filter((lbl) => grouped[lbl]?.length).map((lbl) => ({ label: lbl, factions: grouped[lbl] }));
  }, [meshes, modFilter]);

  const availableLabels = useMemo(() => {
    const s = new Set();
    meshes.forEach((m) =>
      (m.labels || []).forEach((lb) => {
        if (
          !lb.startsWith('era:') &&
          !lb.startsWith('culture:') &&
          !lb.startsWith('armour:') &&
          !lb.startsWith('era_group:') &&
          !lb.startsWith('culture_group:') &&
          !lb.startsWith('armour_group:')
        ) {
          s.add(lb);
        }
      })
    );
    return Array.from(s).sort();
  }, [meshes]);

  const availableEras = useMemo(() => {
    const s = new Set();
    meshes.forEach((m) => {
      if (m.era) s.add(m.era);
    });
    return Array.from(s).sort();
  }, [meshes]);

  const availableCultures = useMemo(() => {
    const s = new Set();
    meshes.forEach((m) => {
      if (m.culture_region) s.add(m.culture_region);
    });
    return Array.from(s).sort();
  }, [meshes]);

  const availableArmours = useMemo(() => {
    const s = new Set();
    meshes.forEach((m) => {
      if (m.armour_level) s.add(m.armour_level);
    });
    return Array.from(s).sort();
  }, [meshes]);

  const filteredMeshes = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = meshes.filter((m) => {
      if (rig === 'weapons' && weaponSub && (weaponItemTypeMap[m.m8]?.item_type || 'equipment') !== weaponSub) return false;
      if (modFilter && !m.skins.some((s) => s.mod === modFilter)) return false;
      if (rig === 'mount' && entityFilter && inferMountSpecies(m) !== entityFilter) return false;
      if (rig === 'stratmap' && roleFilter && m.strat_role !== roleFilter) return false;
      if (rig !== 'weapons' && rig !== 'siege' && rig !== 'mount' && rig !== 'stratmap' && entityFilter && inferEntityType(m, cat) !== entityFilter) return false;
      if (rig === 'humanoid' && roleFilter && m.unit_role !== roleFilter) return false;
      if (factionFilter && !m.skins.some((s) => String(s.fac || '').toLowerCase() === factionFilter)) return false;
      if (eduFactionFilter && !(m.edu_factions || []).includes(eduFactionFilter)) return false;
      if (labelFilter && !(m.labels || []).includes(labelFilter)) return false;
      if (eraFilter && m.era !== eraFilter) return false;
      if (cultureFilter && m.culture_region !== cultureFilter) return false;
      if (armourFilter && m.armour_level !== armourFilter) return false;
      if (curatedFilter === 'curated' && !m.curated) return false;
      if (curatedFilter === 'uncurated' && m.curated) return false;
      if (topoFilter) {
        const hasTopo = m.skels.some((sk) => skelNameToTopo[sk.toLowerCase()]?.topo_sha256 === topoFilter);
        if (!hasTopo) return false;
      }
      if (!q) return true;
      if (
        m.key.toLowerCase().includes(q) ||
        m.msha.toLowerCase().includes(q) ||
        (m.bsha || '').toLowerCase().includes(q) ||
        (m.tsha || '').toLowerCase().includes(q) ||
        (m.labels || []).some((lb) => lb.toLowerCase().includes(q))
      )
        return true;
      if ((m.variants_msha || []).some((v) => v.key.toLowerCase().includes(q) || v.msha.toLowerCase().includes(q))) return true;
      if (m.edu.toLowerCase().includes(q)) return true;
      if (m.skels.some((sk) => sk.toLowerCase().includes(q) || skelNameToTopo[sk.toLowerCase()]?.topo_sha256?.includes(q) || skelNameToTopo[sk.toLowerCase()]?.sk_code?.toLowerCase().includes(q))) return true;
      return m.skins.some(
        (s) =>
          s.code.toLowerCase().includes(q) ||
          s.csha.toLowerCase().includes(q) ||
          s.dsha.toLowerCase().includes(q) ||
          (s.msha || '').toLowerCase().includes(q) ||
          (s.mkey || '').toLowerCase().includes(q) ||
          (s.head_spec || '').toLowerCase().includes(q) ||
          s.fac.toLowerCase().includes(q) ||
          s.mod.toLowerCase().includes(q) ||
          s.occ.toLowerCase().includes(q)
      );
    });
    if (!foldSameBody || !Object.keys(bodyClusters).length) return list;
    const parseUgLevel = (k) => {
      const s = String(k || '').toLowerCase();
      const m = s.match(/(?:^|[_-])ug(?:p|rade)?[_-]?(\d+)/i);
      if (m) return parseInt(m[1], 10);
      if (/(?:^|[_-])upg(?:rade)?(?:$|[_-])/i.test(s)) return 1;
      return 0;
    };
    const seenCid = new Map();
    const folded = [];
    for (const m of list) {
      const info = bodyClusters[m.msha];
      if (!info) {
        folded.push(m);
        continue;
      }
      if (!seenCid.has(info.cid)) {
        const entry = {
          ...m,
          _bodyCid: info.cid,
          _bodyFamilySize: info.size,
          _bodyMembers: info.members,
          _foldedHere: 1,
          _ugLevel: parseUgLevel(m.key),
        };
        seenCid.set(info.cid, entry);
        folded.push(entry);
      } else {
        const cur = seenCid.get(info.cid);
        const curIdx = folded.indexOf(cur);
        const nextCount = cur._foldedHere + 1;
        const candUg = parseUgLevel(m.key);
        const curUg = cur._ugLevel ?? 0;
        if (candUg > curUg || (candUg === curUg && (m.skins?.length || 0) > (cur.skins?.length || 0))) {
          const updated = {
            ...m,
            _bodyCid: info.cid,
            _bodyFamilySize: info.size,
            _bodyMembers: info.members,
            _foldedHere: nextCount,
            _ugLevel: candUg,
          };
          seenCid.set(info.cid, updated);
          if (curIdx >= 0) folded[curIdx] = updated;
        } else {
          cur._foldedHere = nextCount;
        }
      }
    }
    return folded;
  }, [meshes, query, modFilter, entityFilter, roleFilter, factionFilter, eduFactionFilter, labelFilter, eraFilter, cultureFilter, armourFilter, curatedFilter, rig, cat, weaponSub, weaponItemTypeMap, topoFilter, skelNameToTopo, foldSameBody, bodyClusters]);

  const matchAnimFilter = (a, q) => {
    if (a.rig !== rig) return false;
    if (topoFilter && a.topo_sha256 !== topoFilter) return false;
    if (animStyle && a.weapon_style !== animStyle) return false;
    if (!q) return true;
    return (
      a.name.toLowerCase().includes(q) ||
      (a.variants || []).some((v) => v.toLowerCase().includes(q)) ||
      (a.topo_sha256 || '').toLowerCase().includes(q) ||
      (a.sk_code || '').toLowerCase().includes(q) ||
      (a.rep_unit || '').toLowerCase().includes(q) ||
      (a.weapon_skeletons || []).some((w) => w.toLowerCase().includes(q)) ||
      a.slots_preview.some((s) => s.toLowerCase().includes(q)) ||
      a.mods.some((m) => m.toLowerCase().includes(q))
    );
  };

  const filteredAnims = useMemo(() => {
    const q = query.trim().toLowerCase();
    return animSets.filter((a) => matchAnimFilter(a, q));
  }, [animSets, rig, topoFilter, animStyle, query]);

  const filteredOrphans = useMemo(() => {
    const q = query.trim().toLowerCase();
    return orphanAnims.filter((a) => matchAnimFilter(a, q));
  }, [orphanAnims, rig, topoFilter, animStyle, query]);

  const weaponFamilyByM8 = useMemo(() => {
    const map = {};
    weaponFamilies.forEach((f) => {
      (f.variants || []).forEach((v) => { map[v.m8] = f; });
    });
    return map;
  }, [weaponFamilies]);

  const mountFamilyByMsha = useMemo(() => {
    const map = {};
    mountFamilies.forEach((f) => {
      (f.variants || []).forEach((v) => { map[v.msha] = f; });
    });
    return map;
  }, [mountFamilies]);

  const foldedWeaponList = useMemo(() => {
    if (rig === 'mount' && foldSameBody && mountFamilies.length > 0) {
      const seenFam = new Set();
      const out = [];
      for (const m of filteredMeshes) {
        const fam = mountFamilyByMsha[m.msha];
        if (!fam) { out.push(m); continue; }
        if (seenFam.has(fam.family_id)) continue;
        seenFam.add(fam.family_id);
        out.push({ ...m, _mountFamily: fam, _foldedHere: fam.variant_count });
      }
      return out;
    }
    if (rig !== 'weapons' || weaponFamilies.length === 0) return filteredMeshes;
    const seenFam = new Set();
    const out = [];
    for (const m of filteredMeshes) {
      const fam = weaponFamilyByM8[m.m8];
      if (!fam) { out.push(m); continue; }
      if (seenFam.has(fam.family_id)) continue;
      seenFam.add(fam.family_id);
      out.push({ ...m, _weaponFamily: fam, _foldedHere: fam.variant_count });
    }
    return out;
  }, [rig, foldSameBody, mountFamilies, mountFamilyByMsha, weaponFamilies, weaponFamilyByM8, filteredMeshes]);

  const activeList = mode === 'model' ? foldedWeaponList : showOrphans ? filteredOrphans : filteredAnims;
  const totalPages = Math.max(1, Math.ceil(activeList.length / PAGE_SIZE));
  const curPage = Math.min(page, totalPages);
  const pageItems = activeList.slice((curPage - 1) * PAGE_SIZE, curPage * PAGE_SIZE);

  const openMesh = (m) => {
    setSelectedMesh(m);
    setSelectedHeadKey('');
    setSelectedVariantM8(m.m8);
    const url = new URL(window.location.href);
    url.searchParams.set('cat', cat);
    url.searchParams.set('mesh', m.m8);
    window.history.replaceState({}, '', url.toString());
  };

  const closeMesh = () => {
    setSelectedMesh(null);
    setSelectedHeadKey('');
    const url = new URL(window.location.href);
    url.searchParams.delete('mesh');
    window.history.replaceState({}, '', url.toString());
  };

  return (
    <Layout title="M2TW Visual Codex" description="M2TW Unit, Mount, Weapon & Animation Visual Codex">
      <div className="codex-wrap">
        {/* Primary 4-Filter Dropdown Bar (Skeleton / Gender-Species / Faction by Culture / Source Mod) */}
        <div className="codex-toolbar" style={{ marginBottom: 8 }}>
          <select
            className="codex-select"
            value={rig}
            onChange={(e) => selectRig(e.target.value)}
            title="1. 骨架類型 / Skeleton Family"
          >
            {RIG_TABS.map((rt) => (
              <option key={rt.id} value={rt.id}>
                骨架: {rt.label}
              </option>
            ))}
          </select>

          {rigAvailableTopos.length > 0 && (
            <select
              className="codex-select"
              value={topoFilter}
              onChange={(e) => selectTopo(e.target.value)}
              title="精確骨架拓樸 / Exact Skeleton Topology"
            >
              <option value="">All {activeRigObj.code} Topos / 全部拓樸</option>
              {rigAvailableTopos.map(({ tsha, count, t }) => (
                <option key={tsha} value={tsha}>
                  {t
                    ? `${SK_DISPLAY_LABELS[t.sk_code] || t.sk_code} · ${tsha} (${t.bone_count}b · ${count})`
                    : `${tsha} (${count})`}
                </option>
              ))}
            </select>
          )}

          {mode === 'model' && rig === 'weapons' && (
            <select
              className="codex-select"
              value={weaponSub}
              onChange={(e) => {
                setWeaponSub(e.target.value);
                setPage(1);
              }}
              title="2. 武器與配件類型 / Weapon & Accessory Type"
            >
              {WEAPON_SUBCATS.map((ws) => {
                const cnt = ws.id
                  ? meshes.filter((m) => (weaponItemTypeMap[m.m8]?.item_type || 'equipment') === ws.id).length
                  : meshes.length;
                return (
                  <option key={ws.id || 'all'} value={ws.id}>
                    {ws.id ? `${ws.label} (${cnt})` : `武器類型: ${ws.label} (${cnt})`}
                  </option>
                );
              })}
            </select>
          )}

          {mode === 'model' && rig === 'mount' && (
            <select
              className="codex-select"
              value={entityFilter}
              onChange={(e) => {
                setEntityFilter(e.target.value);
                setPage(1);
              }}
              title="2. 坐騎物種 / Mount Species"
            >
              <option value="">物種: All / 全部 ({meshes.length})</option>
              <option value="horse">馬 / Horse ({meshes.filter((m) => inferMountSpecies(m) === 'horse').length})</option>
              <option value="deer">鹿 / Deer ({meshes.filter((m) => inferMountSpecies(m) === 'deer').length})</option>
              <option value="bear">熊 / Bear ({meshes.filter((m) => inferMountSpecies(m) === 'bear').length})</option>
              <option value="elephant">象 / Elephant ({meshes.filter((m) => inferMountSpecies(m) === 'elephant').length})</option>
              <option value="camel">駱駝 / Camel ({meshes.filter((m) => inferMountSpecies(m) === 'camel').length})</option>
              <option value="chariot">戰車 / Chariot ({meshes.filter((m) => inferMountSpecies(m) === 'chariot').length})</option>
              <option value="spider_insect">蜘蛛與蟲蠍 / Spider & Insect ({meshes.filter((m) => inferMountSpecies(m) === 'spider_insect').length})</option>
              <option value="octo">章魚與海怪 / Octo ({meshes.filter((m) => inferMountSpecies(m) === 'octo').length})</option>
              <option value="boar_bull_goat">野豬/公牛/山羊 / Boar, Bull & Goat ({meshes.filter((m) => inferMountSpecies(m) === 'boar_bull_goat').length})</option>
              <option value="wolf_hound">狼與犬 / Wolf & Hound ({meshes.filter((m) => inferMountSpecies(m) === 'wolf_hound').length})</option>
              <option value="flying">飛禽與獅鷲 / Flying & Griffon ({meshes.filter((m) => inferMountSpecies(m) === 'flying').length})</option>
              <option value="fantasy_other">其他奇幻巨獸 / Other Fantasy ({meshes.filter((m) => inferMountSpecies(m) === 'fantasy_other').length})</option>
            </select>
          )}

          {mode === 'model' && rig === 'stratmap' && (
            <select
              className="codex-select"
              value={roleFilter}
              onChange={(e) => {
                setRoleFilter(e.target.value);
                setPage(1);
              }}
              title="2. 戰略角色 / Stratmap Role"
            >
              <option value="">戰略角色: All / 全部 ({meshes.length})</option>
              <option value="general">將軍與領主 / General ({meshes.filter((m) => m.strat_role === 'general').length})</option>
              <option value="captain">隊長 / Captain ({meshes.filter((m) => m.strat_role === 'captain').length})</option>
              <option value="diplomat">外交官 / Diplomat ({meshes.filter((m) => m.strat_role === 'diplomat').length})</option>
              <option value="assassin">刺客 / Assassin ({meshes.filter((m) => m.strat_role === 'assassin').length})</option>
              <option value="spy">間諜 / Spy ({meshes.filter((m) => m.strat_role === 'spy').length})</option>
              <option value="merchant">商人 / Merchant ({meshes.filter((m) => m.strat_role === 'merchant').length})</option>
              <option value="priest">教士與主教 / Priest ({meshes.filter((m) => m.strat_role === 'priest').length})</option>
              <option value="princess">公主 / Princess ({meshes.filter((m) => m.strat_role === 'princess').length})</option>
              <option value="navy">艦隊與船隻 / Navy ({meshes.filter((m) => m.strat_role === 'navy').length})</option>
              <option value="other">其他 / Other ({meshes.filter((m) => m.strat_role === 'other').length})</option>
            </select>
          )}

          {mode === 'model' && rig !== 'weapons' && rig !== 'siege' && rig !== 'mount' && rig !== 'stratmap' && (
            <select
              className="codex-select"
              value={entityFilter}
              onChange={(e) => {
                setEntityFilter(e.target.value);
                setPage(1);
              }}
              title="2. 男女非人 / Gender & Species"
            >
              <option value="">男女非人: All / 全部</option>
              <option value="female">女性 / Female</option>
              <option value="male">男性 / Male</option>
              <option value="nonhuman">非人與坐騎 / Non-Human & Mount</option>
            </select>
          )}

          {mode === 'model' && rig === 'humanoid' && (
            <select
              className="codex-select"
              value={roleFilter}
              onChange={(e) => {
                setRoleFilter(e.target.value);
                setPage(1);
              }}
              title="角色類型 / Unit Role"
            >
              <option value="">角色: All / 全部角色</option>
              <option value="soldier">一般士兵 / Soldier ({meshes.filter((m) => m.unit_role === 'soldier').length})</option>
              <option value="general_officer">將軍與軍官 / General & Officer ({meshes.filter((m) => m.unit_role === 'general_officer').length})</option>
              <option value="banner_bearer">旗手 / Banner Bearer ({meshes.filter((m) => m.unit_role === 'banner_bearer').length})</option>
            </select>
          )}

          {mode === 'model' && availableFactionGroups.length > 0 && (
            <select
              className="codex-select"
              value={factionFilter}
              onChange={(e) => {
                setFactionFilter(e.target.value);
                setPage(1);
              }}
              title="3a. 貼圖勢力 (modeldb) / Texture Faction"
            >
              <option value="">貼圖勢力 (modeldb): All / 全部</option>
              {availableFactionGroups.map((grp) => (
                <optgroup key={grp.label} label={grp.label}>
                  {grp.factions.map((fac) => (
                    <option key={fac} value={fac}>
                      {fac}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          )}

          {mode === 'model' && availableEduFactionGroups.length > 0 && (
            <select
              className="codex-select"
              value={eduFactionFilter}
              onChange={(e) => {
                setEduFactionFilter(e.target.value);
                setPage(1);
              }}
              title="3b. 可招募勢力 (EDU ownership) / Recruitable Faction"
            >
              <option value="">EDU 勢力: All / 全部</option>
              {availableEduFactionGroups.map((grp) => (
                <optgroup key={grp.label} label={grp.label}>
                  {grp.factions.map((fac) => (
                    <option key={fac} value={fac}>
                      {fac}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          )}

          {mode === 'model' && (
            <select
              className="codex-select"
              value={modFilter}
              onChange={(e) => {
                const nextMod = e.target.value;
                setModFilter(nextMod);
                if (nextMod && factionFilter) {
                  const stillValid = meshes.some((m) =>
                    m.skins.some((sk) => sk.mod === nextMod && String(sk.fac || '').toLowerCase() === factionFilter)
                  );
                  if (!stillValid) setFactionFilter('');
                }
                setPage(1);
              }}
              title="4. 來源模組 / Source Mod"
            >
              <option value="">來源模組: All Mods ({availableMods.length})</option>
              {availableMods.map((mod) => (
                <option key={mod} value={mod}>
                  {mod}
                </option>
              ))}
            </select>
          )}
        </div>

        {/* Standalone Animation Codex tab removed; standard idle/ready/hit poses live on each weapon entry */}



        {mode === 'anim' && (
          <div className="codex-tabs">
            {[
              { id: '', label: 'All Actions / 全部動作' },
              { id: 'sword_1h', label: '1H Sword / 單手劍' },
              { id: 'mace_1h', label: '1H Mace / 單手錘' },
              { id: 'axe_1h', label: '1H Axe / 單手斧' },
              { id: 'knife_dagger', label: 'Dagger & Knife / 短刀匕首' },
              { id: 'spear_javelin', label: 'Spear & Javelin / 長槍標槍' },
              { id: 'pike_halberd', label: 'Pike & Halberd / 長戟長矛' },
              { id: 'two_handed', label: '2H / 雙手武器' },
              { id: 'bow', label: 'Bow & Sling / 弓箭投石' },
              { id: 'crossbow', label: 'Crossbow / 弩' },
              { id: 'gunpowder', label: 'Gunpowder / 火器' },
              { id: 'mount', label: 'Mount / 坐騎' },
              { id: 'elephant_crew', label: 'Elephant Crew / 象背乘員' },
              { id: 'siege', label: 'Siege / 攻城' },
              { id: 'nonhuman', label: 'Non-Human / 奇幻' },
              { id: 'other', label: 'Other / 其他' },
            ].map((r) => (
              <button
                key={r.id || 'all'}
                type="button"
                className={`codex-tab ${animStyle === r.id ? 'active' : ''}`}
                onClick={() => {
                  setAnimStyle(r.id);
                  setPage(1);
                }}
              >
                <span>{r.label}</span>
              </button>
            ))}
          </div>
        )}

        {mode === 'model' && (
          <div className="codex-tabs">
            {[
              { id: '', label: `All / 全部 (${meshes.length})` },
              { id: 'curated', label: `✓ Curated / 已人工確認 (${meshes.filter((m) => m.curated).length})` },
              { id: 'uncurated', label: `○ Uncurated / 待整理 (${meshes.filter((m) => !m.curated).length})` },
            ].map((st) => (
              <button
                key={st.id || 'all-status'}
                type="button"
                className={`codex-tab ${curatedFilter === st.id ? 'active' : ''}`}
                onClick={() => {
                  setCuratedFilter(st.id);
                  setPage(1);
                }}
              >
                <span>{st.label}</span>
              </button>
            ))}
            {availableLabels.length > 0 && (
              <>
                <span style={{ alignSelf: 'center', opacity: 0.4, padding: '0 4px' }}>|</span>
                <button
                  type="button"
                  className={`codex-tab ${labelFilter === '' ? 'active' : ''}`}
                  onClick={() => {
                    setLabelFilter('');
                    setPage(1);
                  }}
                >
                  <span>All Labels</span>
                </button>
                {availableLabels.map((lb) => (
                  <button
                    key={lb}
                    type="button"
                    className={`codex-tab ${labelFilter === lb ? 'active' : ''}`}
                    onClick={() => {
                      setLabelFilter(labelFilter === lb ? '' : lb);
                      setPage(1);
                    }}
                  >
                    <span>
                      {lb} ({meshes.filter((m) => (m.labels || []).includes(lb)).length})
                    </span>
                  </button>
                ))}
              </>
            )}
          </div>
        )}

        <div className="codex-toolbar">
          <input
            type="text"
            className="codex-search"
            placeholder={
              mode === 'model'
                ? 'Search Short Code (M2-00001), SK-01, SHA256, Mesh, Faction, Skeleton...'
                : 'Search Animation Set (MTW2_Swordsman...), SK-01, topo_sha256, Unit...'
            }
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setPage(1);
            }}
          />
          {mode === 'model' && availableEras.length > 0 && (
            <select
              className="codex-select"
              value={eraFilter}
              onChange={(e) => {
                setEraFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Eras / 全部時代 ({availableEras.length})</option>
              {availableEras.map((er) => (
                <option key={er} value={er}>
                  {er}
                </option>
              ))}
            </select>
          )}
          {mode === 'model' && availableCultures.length > 0 && (
            <select
              className="codex-select"
              value={cultureFilter}
              onChange={(e) => {
                setCultureFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Cultures / 全部文化 ({availableCultures.length})</option>
              {availableCultures.map((cu) => (
                <option key={cu} value={cu}>
                  {cu}
                </option>
              ))}
            </select>
          )}
          {mode === 'model' && availableArmours.length > 0 && (
            <select
              className="codex-select"
              value={armourFilter}
              onChange={(e) => {
                setArmourFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Armour / 全部裝甲 ({availableArmours.length})</option>
              {availableArmours.map((ar) => (
                <option key={ar} value={ar}>
                  {ar}
                </option>
              ))}
            </select>
          )}
          {mode === 'anim' && (
            <div style={{ display: 'flex', gap: 6 }}>
              <button
                type="button"
                className={`codex-tab ${!showOrphans ? 'active' : ''}`}
                onClick={() => {
                  setShowOrphans(false);
                  setPage(1);
                }}
              >
                Visual Previews ({filteredAnims.length})
              </button>
              <button
                type="button"
                className={`codex-tab ${showOrphans ? 'active' : ''}`}
                onClick={() => {
                  setShowOrphans(true);
                  setPage(1);
                }}
              >
                Orphan / Unlinked Table ({filteredOrphans.length})
              </button>
            </div>
          )}
            <div className="codex-tabs" style={{ marginBottom: 0 }}>
              <button
                type="button"
                className={`codex-tab ${foldSameBody ? 'active' : ''}`}
                onClick={() => {
                  setFoldSameBody((v) => !v);
                  setPage(1);
                }}
              >
                {foldSameBody ? '✓ Fold Same-Body / 已摺疊同身體' : '○ Fold Same-Body / 展開全部'}
              </button>
            </div>
          <div className="codex-count">
            {mode === 'model'
              ? loading
                ? 'Loading...'
                : `${filteredMeshes.length.toLocaleString()} ${foldSameBody ? 'cards' : 'meshes'}`
              : showOrphans
              ? `${filteredOrphans.length.toLocaleString()} table rows`
              : `${filteredAnims.length.toLocaleString()} animation sets`}
          </div>
        </div>

        {mode === 'model' ? (
          loading ? (
            <div className="codex-loading">Loading category data...</div>
          ) : (
            <>
            {rig === 'weapons' && (
              <div className="codex-tabs" style={{ marginBottom: 10 }}>
                {[
                  { id: 'idle', label: 'IDLE / 待機' },
                  { id: 'ready', label: 'READY / 戰備架式' },
                  { id: 'hit', label: 'HIT / 攻擊揮擊' },
                ].map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    className={`codex-tab ${weaponPose === p.id ? 'active' : ''}`}
                    onClick={() => setWeaponPose(p.id)}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            )}
            <div className="codex-grid">
              {pageItems.map((m) => {
                const rep = m.skins[0];
                const codeRange =
                  m.skins.length === 1 ? rep.code : `${rep.code} ~ ${m.skins[m.skins.length - 1].code}`;
                const topo = m.skels.length ? skelNameToTopo[m.skels[0].toLowerCase()] : null;
                const w8 = rig === 'weapons' ? weapons8ViewMap[m.m8] : null;
                const cardImg = w8?.poses?.[weaponPose]
                  ? `${imgPrefix}weapons_8view/${m.m8}_${weaponPose}_8view.webp${IMG_CACHE_BUST}`
                  : rig === 'stratmap'
                    ? `${imgPrefix}stratmap/${rep.cid}__front.webp${IMG_CACHE_BUST}`
                    : `${imgPrefix}${rep.cid}__front.webp${IMG_CACHE_BUST}`;
                return (
                  <div key={m.msha + m.key} className="codex-card" onClick={() => openMesh(m)}>
                    <div className="codex-card-img">
                      <img src={cardImg} alt={m.key} loading="lazy" />
                      <span className="codex-skin-pill">
                        {(() => {
                          const texCnt = new Set(m.skins.map((s) => s.dsha || s.csha)).size;
                          const headCnt = (m.variants_msha || []).length;
                          const base = headCnt > 1 ? `${texCnt} tex · ${headCnt} heads` : `${texCnt} textures`;
                          return m._foldedHere > 1 ? `${base} · 同身體 ×${m._foldedHere}` : base;
                        })()}
                      </span>
                    </div>
                    <div className="codex-card-body">
                      <div className="codex-card-title" title={`${m.mp || ''} / ${m.key}`}>
                        {m.curated ? '✓ ' : ''}
                        {rig === 'weapons'
                          ? (m._weaponFamily ? m._weaponFamily.display_name : formatWeaponTitle(m))
                          : m.key}
                      </div>
                      <div className="codex-card-code">
                        {codeRange}
                        {topo ? ` · ${topo.sk_code} (${topo.topo_sha256.slice(0, 8)})` : ''}
                        {(m.labels || []).length > 0 ? ` · [${m.labels.join(', ')}]` : ''}
                      </div>
                      <div className="codex-card-skel" title={m.skels.join(', ')}>
                        {m.skels.length ? m.skels.join(', ') : 'No skeleton'}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
            </>
          )
        ) : showOrphans ? (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.85rem' }}>
              <thead>
                <tr style={{ borderBottom: '1px solid var(--ifm-color-emphasis-300)', textAlign: 'left' }}>
                  <th style={{ padding: '6px 8px' }}>Skeleton / 骨架</th>
                  <th style={{ padding: '6px 8px' }}>Topo / 拓樸</th>
                  <th style={{ padding: '6px 8px' }}>Style</th>
                  <th style={{ padding: '6px 8px' }}>Slots</th>
                  <th style={{ padding: '6px 8px' }}>Variants / 合併子動作</th>
                  <th style={{ padding: '6px 8px' }}>Mods</th>
                </tr>
              </thead>
              <tbody>
                {pageItems.map((a) => (
                  <tr key={a.name} style={{ borderBottom: '1px solid var(--ifm-color-emphasis-200)' }}>
                    <td style={{ padding: '6px 8px' }}>
                      <code>{a.name}</code>
                    </td>
                    <td style={{ padding: '6px 8px' }}>
                      {a.sk_code} · <code>{a.topo_sha256 || '-'}</code> ({a.bone_count}b)
                    </td>
                    <td style={{ padding: '6px 8px' }}>{a.weapon_style}</td>
                    <td style={{ padding: '6px 8px' }}>{a.slot_count}</td>
                    <td style={{ padding: '6px 8px' }}>{(a.variants || []).join(', ') || '-'}</td>
                    <td style={{ padding: '6px 8px' }}>{a.mods.join(', ')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="codex-anim-list">
            {pageItems.map((a) => (
              <div key={a.name} className="codex-skin-block">
                <div className="codex-skin-head">
                  <div>
                    <strong>{a.name}</strong>{' '}
                    {a.sk_code && (
                      <span className="codex-badge" title={`Skeleton Topology SHA256: ${a.topo_sha256}`}>
                        {a.sk_code} · {a.topo_sha256 || 'unparsed'} ({a.bone_count}b)
                      </span>
                    )}{' '}
                    <span className="codex-badge">{a.weapon_style}</span>{' '}
                    <span className="codex-badge">{a.slot_count} slots</span>
                    {a.variants && a.variants.length > 0 && (
                      <span className="codex-badge" title={a.variants.join(', ')}>
                        +{a.variants.length} merged variants
                      </span>
                    )}
                  </div>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {a.topo_sha256 && <CopyBtn label="TopoSHA" value={a.topo_sha256} />}
                    <button
                      type="button"
                      className="codex-copy-btn"
                      onClick={() => {
                        setQuery(a.name);
                        setMode('model');
                        setPage(1);
                      }}
                    >
                      Filter Models Using {a.name} →
                    </button>
                  </div>
                </div>
                {a.img && (
                  <div className="codex-heads">
                    <img src={`${imgPrefix}${a.img}`} alt={`${a.name} keyframes`} loading="lazy" />
                  </div>
                )}
                <div className="codex-meta-grid">
                  {a.rep_unit && (
                    <div>
                      <b>Preview Unit:</b> <code>{a.rep_unit}</code>
                    </div>
                  )}
                  {a.variants && a.variants.length > 0 && (
                    <div>
                      <b>Merged Variants:</b> {a.variants.join(', ')}
                    </div>
                  )}
                  {a.weapon_skeletons && a.weapon_skeletons.length > 0 && (
                    <div>
                      <b>Linked Weapons:</b> {a.weapon_skeletons.join(', ')}
                    </div>
                  )}
                  <div>
                    <b>Slots:</b> {a.slots_preview.map((s) => `\`${s}\``).join(', ')}
                  </div>
                  <div>
                    <b>Mods:</b> {a.mods.join(', ')}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="codex-pager">
          <button type="button" disabled={curPage <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
            Prev
          </button>
          <span>
            Page {curPage} / {totalPages}
          </span>
          <button
            type="button"
            disabled={curPage >= totalPages}
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
          >
            Next
          </button>
        </div>

        {selectedMesh && (
          <div className="codex-modal-backdrop" onClick={closeMesh}>
            <div className="codex-modal" onClick={(e) => e.stopPropagation()}>
              <div className="codex-modal-header">
                <div>
                  <h2 style={{ margin: 0 }}>
                    {selectedMesh.key}
                    {(selectedMesh.labels || []).map((lb) => (
                      <span
                        key={lb}
                        className="codex-copy-btn"
                        style={{ marginLeft: 8, fontSize: '0.7rem', verticalAlign: 'middle' }}
                      >
                        {lb}
                      </span>
                    ))}
                  </h2>
                  <div className="codex-modal-sub">
                    Mesh SHA256: <code>{selectedMesh.msha}</code> · Path: <code>{selectedMesh.mp}</code>
                    {selectedMesh.tsha && (
                      <>
                        {' '}
                        · Torso SHA256: <code>{selectedMesh.tsha.slice(0, 12)}</code>
                      </>
                    )}
                    {selectedMesh.bsha && (
                      <>
                        {' '}
                        · Body SHA256: <code>{selectedMesh.bsha.slice(0, 12)}</code>
                      </>
                    )}
                  </div>
                  {rig !== 'weapons' && rig !== 'mount' && selectedMesh._bodyMembers && selectedMesh._bodyMembers.length > 1 && (
                    <div style={{ marginTop: 8, padding: '8px 10px', background: 'rgba(255,215,120,0.08)', border: '1px solid rgba(255,215,120,0.35)', borderRadius: 6 }}>
                      <div style={{ fontSize: '0.78rem', marginBottom: 6, display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                        <span>
                          <b>Same-Body / UG Family · 同身體升級家族</b> <code>{selectedMesh._bodyCid}</code> ({selectedMesh._bodyMembers.length} meshes)
                        </span>
                        <select
                          value={selectedMesh.msha}
                          aria-label="Switch UG level or family member"
                          onChange={(e) => {
                            const nextSha = e.target.value;
                            const found = meshes.find((x) => x.msha === nextSha);
                            if (found) {
                              setSelectedHeadKey('');
                              setSelectedMesh({
                                ...found,
                                _bodyCid: selectedMesh._bodyCid,
                                _bodyFamilySize: selectedMesh._bodyFamilySize,
                                _bodyMembers: selectedMesh._bodyMembers,
                                _foldedHere: selectedMesh._foldedHere,
                              });
                            }
                          }}
                          style={{
                            fontSize: '0.76rem',
                            padding: '2px 6px',
                            borderRadius: 4,
                            border: '1px solid var(--ifm-color-emphasis-400)',
                            background: 'var(--ifm-background-surface-color)',
                            color: 'var(--ifm-font-color-base)',
                          }}
                        >
                          {[...selectedMesh._bodyMembers]
                            .sort((a, b) => {
                              const lv = (k) => {
                                const m = String(k || '').toLowerCase().match(/(?:^|[_-])ug(?:p|rade)?[_-]?(\d+)/i);
                                if (m) return parseInt(m[1], 10);
                                if (/(?:^|[_-])upg(?:rade)?(?:$|[_-])/i.test(String(k || ''))) return 1;
                                return 0;
                              };
                              return lv(b.key) - lv(a.key) || String(a.key).localeCompare(String(b.key));
                            })
                            .map((mem) => {
                              const exists = meshes.some((x) => x.msha === mem.sha);
                              return (
                                <option key={mem.sha} value={mem.sha} disabled={!exists}>
                                  {mem.key} ({mem.mod.split('@')[0]}, {mem.sha.slice(0, 6)}, h={mem.h}){exists ? '' : ' [not in current rig]'}
                                </option>
                              );
                            })}
                        </select>
                      </div>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                        {selectedMesh._bodyMembers.map((mem) => (
                          <button
                            key={mem.sha}
                            type="button"
                            className="codex-copy-btn"
                            style={{
                              fontSize: '0.7rem',
                              fontWeight: mem.sha === selectedMesh.msha ? 700 : 400,
                              borderColor: mem.sha === selectedMesh.msha ? 'var(--ifm-color-primary)' : undefined,
                            }}
                            title={`Click to view ${mem.key} (${mem.sha})`}
                            onClick={() => {
                              const found = meshes.find((x) => x.msha === mem.sha);
                              if (found) {
                                setSelectedHeadKey('');
                                setSelectedMesh({
                                  ...found,
                                  _bodyCid: selectedMesh._bodyCid,
                                  _bodyFamilySize: selectedMesh._bodyFamilySize,
                                  _bodyMembers: selectedMesh._bodyMembers,
                                  _foldedHere: selectedMesh._foldedHere,
                                });
                              } else {
                                navigator.clipboard?.writeText(mem.sha);
                              }
                            }}
                          >
                            {mem.sha === selectedMesh.msha ? '▸ ' : ''}
                            {mem.mod.split('@')[0]}/{mem.key} ({mem.sha.slice(0, 6)}, h={mem.h})
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                  <div className="codex-modal-sub">
                    Skeletons:{' '}
                    {selectedMesh.skels.map((s) => (
                      <button
                        key={s}
                        type="button"
                        className="codex-copy-btn"
                        style={{ marginRight: 6 }}
                        onClick={() => {
                          setQuery(s);
                          setPage(1);
                          closeMesh();
                        }}
                        title={`Filter Codex by: ${s}`}
                      >
                        {s}
                      </button>
                    ))}
                    {' · '}
                    <a href="/guide/skeletons" target="_blank" rel="noreferrer">
                      Skeleton & Animation Guide
                    </a>
                    {selectedMesh.md && (
                      <>
                        {' · '}
                        <a
                          href={`https://github.com/M2TW-Mod-Factory/m2tw-unit-catalog/blob/main/catalog_md/${cat}/${selectedMesh.md}`}
                          target="_blank"
                          rel="noreferrer"
                        >
                          Raw Markdown on GitHub
                        </a>
                      </>
                    )}
                  </div>
                  {selectedMesh.edu && <div className="codex-modal-sub">Units: {selectedMesh.edu}</div>}
                </div>
                <button type="button" className="codex-close-btn" onClick={closeMesh}>
                  ✕
                </button>
              </div>

              <div className="codex-modal-body">
                {(() => {
                  const byHead = new Map();
                  if (cat !== '13_weapons_shields') {
                    for (const s of selectedMesh.skins) {
                      const hKey = s.head_spec || s.msha || selectedMesh.msha;
                      if (!byHead.has(hKey)) {
                        byHead.set(hKey, {
                          key: hKey,
                          rep: s,
                          label: s.head_spec || s.mkey || selectedMesh.key,
                          count: 1,
                        });
                      } else {
                        byHead.get(hKey).count += 1;
                      }
                    }
                  }
                  const headList = Array.from(byHead.values());
                  const filteredSkins = selectedHeadKey
                    ? selectedMesh.skins.filter((s) => (s.head_spec || s.msha || selectedMesh.msha) === selectedHeadKey)
                    : selectedMesh.skins;

                  const byTex = new Map();
                  for (const s of filteredSkins) {
                    const key = s.dsha || s.csha;
                    if (!byTex.has(key)) {
                      byTex.set(key, {
                        rep: s,
                        count: 1,
                        facs: new Set(s.fac ? [s.fac] : []),
                        mods: new Set(s.mod ? [s.mod] : []),
                        headSpecs: new Set(s.head_spec ? [s.head_spec] : []),
                        occs: new Set(s.occ ? [s.occ] : []),
                      });
                    } else {
                      const g = byTex.get(key);
                      g.count += 1;
                      if (s.fac) g.facs.add(s.fac);
                      if (s.mod) g.mods.add(s.mod);
                      if (s.head_spec) g.headSpecs.add(s.head_spec);
                      if (s.occ) g.occs.add(s.occ);
                    }
                  }
                  const texCards = Array.from(byTex.values());

                  return (
                    <>
                      {rig === 'mount' && (() => {
                        const mf = mountFamilyByMsha[selectedMesh.msha] || selectedMesh._mountFamily;
                        if (!mf || mf.variants.length <= 1) return null;
                        return (
                          <div style={{ marginBottom: 14, padding: '8px 12px', borderRadius: 6, background: 'rgba(154,160,166,0.12)', border: '1px solid rgba(154,160,166,0.3)', display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center', fontSize: 12 }}>
                            <span>坐騎家族：<strong>{mf.family_id}</strong>（<code>{mf.base_mesh_name}</code>）</span>
                            <span>· 統一骨架：<code>{mf.unified_rig}</code></span>
                            <span>· 動作組：<code>{(mf.anim_sets || []).join(', ')}</code></span>
                            <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                              <span>變體 ({mf.variants.length})：</span>
                              <select
                                className="codex-select"
                                style={{ padding: '2px 8px', fontSize: 12 }}
                                value={selectedMesh.msha}
                                onChange={(e) => {
                                  const next = meshes.find((mm) => mm.msha === e.target.value);
                                  if (next) openMesh(next);
                                }}
                              >
                                {mf.variants.map((v, vi) => (
                                  <option key={v.msha} value={v.msha}>
                                    #{vi + 1} · {v.key} ({v.source_mod})
                                  </option>
                                ))}
                              </select>
                            </label>
                          </div>
                        );
                      })()}
                      {headList.length > 1 && (
                        <div style={{ marginBottom: 18, paddingBottom: 14, borderBottom: '1px solid var(--ifm-color-emphasis-300)' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                            <strong style={{ fontSize: '0.92rem' }}>
                              Heads / Helmets on this Torso ({headList.length})
                            </strong>
                            {selectedHeadKey && (
                              <button
                                type="button"
                                className="codex-copy-btn"
                                onClick={() => setSelectedHeadKey('')}
                              >
                                Show All Heads
                              </button>
                            )}
                          </div>
                          <div style={{ display: 'flex', gap: 10, overflowX: 'auto', paddingBottom: 8, alignItems: 'flex-start' }}>
                            {headList.map((h) => {
                              const active = selectedHeadKey === h.key;
                              return (
                                <button
                                  key={h.key}
                                  type="button"
                                  onClick={() => setSelectedHeadKey(active ? '' : h.key)}
                                  title={h.label}
                                  style={{
                                    flex: '0 0 120px',
                                    width: 120,
                                    minWidth: 120,
                                    maxWidth: 120,
                                    overflow: 'hidden',
                                    boxSizing: 'border-box',
                                    textAlign: 'left',
                                    padding: 6,
                                    borderRadius: 8,
                                    cursor: 'pointer',
                                    border: active ? '2px solid var(--ifm-color-primary)' : '1px solid var(--ifm-color-emphasis-300)',
                                    background: active ? 'var(--ifm-color-emphasis-100)' : 'transparent',
                                  }}
                                >
                                  <div style={{ width: '100%', height: 112, overflow: 'hidden', borderRadius: 4, background: '#1e232a', position: 'relative' }}>
                                    <img
                                      src={`${imgPrefix}${h.rep.cid}__front.webp`}
                                      alt={h.label}
                                      loading="lazy"
                                      style={{
                                        width: '100%',
                                        height: '100%',
                                        objectFit: 'cover',
                                        transform: 'scale(2.65)',
                                        transformOrigin: '50% 18%',
                                        display: 'block',
                                      }}
                                    />
                                  </div>
                                  <div style={{ fontSize: '0.72rem', marginTop: 4, fontWeight: 600, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', width: '100%' }} title={h.label}>
                                    {h.label}
                                  </div>
                                  <div style={{ fontSize: '0.68rem', opacity: 0.7 }}>
                                    {h.count} {h.count === 1 ? 'skin' : 'skins'}
                                  </div>
                                </button>
                              );
                            })}
                          </div>
                        </div>
                      )}

                      <div style={{ fontSize: '0.88rem', fontWeight: 600, marginBottom: 10 }}>
                        Color / Faction Textures ({texCards.length})
                        {selectedHeadKey ? ` · Filtered by head` : ''}
                      </div>

                      {texCards.map(({ rep: s, count, facs, mods, headSpecs, occs }) => {
                    const facStr = Array.from(facs).slice(0, 5).join(', ') + (facs.size > 5 ? ` (+${facs.size - 5})` : '');
                    const modStr = Array.from(mods).join(', ');
                    const headSpecStr = Array.from(headSpecs).join(' || ');
                    const occList = Array.from(occs);
                    const occStr = occList.slice(0, 4).join(', ') + (occList.length > 4 ? ` (+${occList.length - 4} more)` : '');
                    return (
                  <div key={s.dsha || s.csha} className="codex-skin-block">
                    <div className="codex-skin-head">
                      <strong>
                        {s.code} · {facStr} ({modStr})
                        {count > 1 ? ` · ×${count}` : ''}
                        {s.mkey && s.mkey !== selectedMesh.key ? ` · Mesh: ${s.mkey}` : ''}
                      </strong>
                      <div className="codex-copy-row">
                        <CopyBtn label="Code" value={s.code} />
                        <CopyBtn label="Combo" value={s.csha} />
                        <CopyBtn label="Mesh" value={s.msha || selectedMesh.msha} />
                        <CopyBtn label="Diffuse" value={s.dsha} />
                        <CopyBtn label="Att" value={s.asha} />
                      </div>
                    </div>

                    {rig === 'weapons' && weapons8ViewMap[selectedMesh.m8] ? (
                      <div className="codex-views" style={{ flexDirection: 'column', gap: 10 }}>
                        {(() => {
                          const fam = weaponFamilyByM8[selectedMesh.m8] || selectedMesh._weaponFamily;
                          const activeM8 = (fam && selectedVariantM8 && fam.variants.some((v) => v.m8 === selectedVariantM8))
                            ? selectedVariantM8
                            : selectedMesh.m8;
                          const it = weaponItemTypeMap[activeM8];
                          const w8 = weapons8ViewMap[activeM8] || weapons8ViewMap[selectedMesh.m8];
                          const dual = weaponDualModeMap[activeM8];
                          const origMode = w8?.mounted ? 'mounted' : 'foot';
                          const hasAltImages = Boolean(dual?.poses?.idle);
                          const activeMode = (hasAltImages && weaponModeView === dual.alt_mode) ? dual.alt_mode : origMode;
                          const typeLabel = it ? (WEAPON_ITEM_TYPE_LABELS[it.item_type] || it.item_type) : w8?.kit_group;
                          const companions = it?.companion_slots || [];
                          return (
                            <>
                              <div style={{ fontSize: 12, opacity: 0.92, display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
                                <span>編號：<strong>{fam ? fam.family_id : formatWeaponTitle(selectedMesh)}</strong></span>
                                <span>· 武器種類：<strong>{typeLabel}</strong></span>
                                {fam && fam.variants.length > 1 && (
                                  <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                                    <span>變體 ({fam.variants.length})：</span>
                                    <select
                                      className="codex-select"
                                      style={{ padding: '2px 8px', fontSize: 12 }}
                                      value={activeM8}
                                      onChange={(e) => setSelectedVariantM8(e.target.value)}
                                    >
                                      {fam.variants.map((v, vi) => (
                                        <option key={v.m8} value={v.m8}>
                                          #{vi + 1} · {v.variant} ({v.m8})
                                        </option>
                                      ))}
                                    </select>
                                  </label>
                                )}
                                {hasAltImages ? (
                                  <span style={{ display: 'inline-flex', gap: 4 }}>
                                    <button
                                      type="button"
                                      className={`codex-tab ${activeMode === 'foot' ? 'active' : ''}`}
                                      style={{ padding: '2px 8px', fontSize: 11 }}
                                      onClick={() => setWeaponModeView('foot')}
                                    >
                                      步戰 / Foot
                                    </button>
                                    <button
                                      type="button"
                                      className={`codex-tab ${activeMode === 'mounted' ? 'active' : ''}`}
                                      style={{ padding: '2px 8px', fontSize: 11 }}
                                      onClick={() => setWeaponModeView('mounted')}
                                    >
                                      騎乘 / Mounted
                                    </button>
                                  </span>
                                ) : (
                                  <span>· 模式：<code>{origMode === 'mounted' ? '騎乘 / Mounted' : '步戰 / Foot'}</code></span>
                                )}
                              </div>
                              {companions.length > 0 && (
                                <div style={{ fontSize: 12, padding: '6px 10px', borderRadius: 6, background: 'rgba(154,160,166,0.12)', border: '1px solid rgba(154,160,166,0.3)' }}>
                                  <strong>綁定配套狀態（未選中/缺件以灰色替代品呈現）：</strong>{' '}
                                  {companions.map((c, idx) => (
                                    <code key={c} style={{ marginRight: 6 }}>
                                      {idx > 0 ? '↔ ' : ''}{c}
                                    </code>
                                  ))}
                                </div>
                              )}
                              {['idle', 'ready', 'hit'].map((poseId) => {
                                const useAlt = hasAltImages && activeMode === dual.alt_mode;
                                const pSrc = useAlt ? dual.poses[poseId] : w8?.poses?.[poseId];
                                if (!pSrc) return null;
                                const imgSrc = useAlt
                                  ? `${imgPrefix}weapons_8view/${activeM8}_${dual.alt_mode}_${poseId}_8view.webp${IMG_CACHE_BUST}`
                                  : `${imgPrefix}weapons_8view/${activeM8}_${poseId}_8view.webp${IMG_CACHE_BUST}`;
                                return (
                                  <figure key={`${activeM8}-${activeMode}-${poseId}`} style={{ margin: 0 }}>
                                    <img
                                      src={imgSrc}
                                      alt={`${activeM8} ${activeMode} ${poseId} 8-view`}
                                      loading="lazy"
                                      style={{ cursor: 'zoom-in', width: '100%' }}
                                      title="Click to zoom / 點擊放大"
                                      onClick={() => { setZoomLevel(2); setZoomImg({ src: imgSrc, label: `${fam ? fam.family_id : activeM8} · ${activeMode.toUpperCase()} · ${poseId.toUpperCase()} 8-View` }); }}
                                    />
                                    <figcaption>{activeMode.toUpperCase()} · {poseId.toUpperCase()} · 8-View Turntable (click to zoom)</figcaption>
                                  </figure>
                                );
                              })}
                            </>
                          );
                        })()}
                      </div>
                    ) : (
                    <div className="codex-views">
                      <figure>
                        <img
                          src={`${imgPrefix}${rig === 'stratmap' ? 'stratmap/' : ''}${s.cid}__front.webp${IMG_CACHE_BUST}`}
                          alt={`${s.code} front`}
                          loading="lazy"
                          style={{ cursor: 'zoom-in' }}
                          title="Click to zoom / 點擊放大"
                          onClick={() => { setZoomLevel(2); setZoomImg({ src: `${imgPrefix}${rig === 'stratmap' ? 'stratmap/' : ''}${s.cid}__front.webp${IMG_CACHE_BUST}`, label: `${s.code} · Front` }); }}
                        />
                        <figcaption>{cat === '13_weapons_shields' ? '3/4 View (click to zoom)' : 'Front T-pose (click to zoom)'}</figcaption>
                      </figure>
                      {cat !== '13_weapons_shields' && (
                        <figure>
                          <img
                            src={`${imgPrefix}${rig === 'stratmap' ? 'stratmap/' : ''}${s.cid}__back.webp${IMG_CACHE_BUST}`}
                            alt={`${s.code} back`}
                            loading="lazy"
                            style={{ cursor: 'zoom-in' }}
                            title="Click to zoom / 點擊放大"
                            onClick={() => { setZoomLevel(2); setZoomImg({ src: `${imgPrefix}${rig === 'stratmap' ? 'stratmap/' : ''}${s.cid}__back.webp${IMG_CACHE_BUST}`, label: `${s.code} · Back` }); }}
                          />
                          <figcaption>Back T-pose (click to zoom)</figcaption>
                        </figure>
                      )}
                    </div>
                    )}

                    {(s.heads || headSpecStr) && (
                      <div className="codex-heads">
                        <div className="codex-heads-label">
                          Supported Heads / Helmets:{' '}
                          {headSpecStr ? <code>{headSpecStr}</code> : null}
                        </div>
                        {s.heads && (
                          <img
                            src={`${imgPrefix}${s.cid}__heads.webp`}
                            alt={`${s.code} heads`}
                            loading="lazy"
                            style={{ cursor: 'zoom-in' }}
                            title="Click to zoom / 點擊放大"
                            onClick={() => { setZoomLevel(2); setZoomImg({ src: `${imgPrefix}${s.cid}__heads.webp`, label: `${s.code} · Heads` }); }}
                          />
                        )}
                      </div>
                    )}

                    <div className="codex-meta-grid">
                      <div>
                        <b>Occurrences:</b> {occStr}
                      </div>
                      <div>
                        <b>Diffuse Path:</b> <code>{s.dp}</code>
                      </div>
                      <div>
                        <b>Body Submeshes:</b> {s.sub}
                      </div>
                      <div>
                        <b>Stripped Weapons:</b> {s.wep}
                      </div>
                    </div>
                  </div>
                    );
                  })}
                    </>
                  );
                })()}
              </div>
            </div>
          </div>
        )}
        {zoomImg && (
          <div
            onClick={() => setZoomImg(null)}
            onWheel={(e) => {
              e.preventDefault();
              setZoomLevel((lv) => Math.max(1, Math.min(4, +(lv + (e.deltaY < 0 ? 0.5 : -0.5)).toFixed(1))));
            }}
            style={{
              position: 'fixed',
              inset: 0,
              zIndex: 9999,
              background: 'rgba(8, 10, 14, 0.92)',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              padding: 16,
            }}
          >
            <div
              onClick={(e) => e.stopPropagation()}
              style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}
            >
              <strong style={{ color: '#f3e7c9', marginRight: 8 }}>{zoomImg.label}</strong>
              {[1, 2, 3, 4].map((lv) => (
                <button
                  key={lv}
                  type="button"
                  className={`codex-copy-btn ${zoomLevel === lv ? 'active' : ''}`}
                  style={zoomLevel === lv ? { borderColor: '#e0b860', color: '#ffe5a0' } : undefined}
                  onClick={() => setZoomLevel(lv)}
                >
                  {lv}×
                </button>
              ))}
              <button type="button" className="codex-copy-btn" onClick={() => setZoomImg(null)}>
                Close (Esc)
              </button>
            </div>
            <div
              onClick={(e) => e.stopPropagation()}
              style={{
                maxWidth: '94vw',
                maxHeight: '84vh',
                overflow: 'auto',
                border: '1px solid rgba(255,255,255,0.18)',
                borderRadius: 8,
                background: '#111419',
                padding: 8,
              }}
            >
              <img
                src={zoomImg.src}
                alt={zoomImg.label}
                style={{
                  display: 'block',
                  width: `${Math.round(360 * zoomLevel)}px`,
                  maxWidth: 'none',
                  height: 'auto',
                  cursor: zoomLevel >= 4 ? 'zoom-out' : 'zoom-in',
                }}
                onClick={() => setZoomLevel((lv) => (lv >= 4 ? 1 : lv + 1))}
              />
            </div>
          </div>
        )}
      </div>
    </Layout>
  );
}
