const COIMBATORE = { lat: 11.0168, lon: 76.9558 };
const token = localStorage.getItem("wsr_token");
const $ = id => document.getElementById(id);

let subscriptionKey = "";
let areas = [];
let lastSource = null, lastDestination = null;
let primaryRouteObj = null, altRouteObj = null;
let isDay = true, isWomenModeOn = false;
let map, routeDS, markerDS, popup;

function logout() {
  localStorage.removeItem("wsr_token"); localStorage.removeItem("wsr_name");
  location.replace("login.html");
}

async function api(path, opts = {}) {
  const r = await fetch("/api" + path, {
    ...opts,
    headers: { "Content-Type": "application/json", Authorization: "Bearer " + token }
  });
  if (r.status === 401) { logout(); throw new Error("Session expired"); }
  return r;
}

async function start() {
  $("userName").textContent = localStorage.getItem("wsr_name") || "";
  $("logoutBtn").onclick = logout;

  const cfg = await (await api("/config")).json();
  subscriptionKey = cfg.azureKey;
  if (!subscriptionKey) { alert("Azure Maps key is missing on the server (set AZURE_MAPS_KEY)."); return; }

  areas = await (await api("/areas")).json();
  $("areaList").innerHTML = areas.map(a => `<option value="${a.name}">`).join("");

  map = new atlas.Map("myMap", {
    center: [COIMBATORE.lon, COIMBATORE.lat],
    zoom: 11,
    authOptions: { authType: "subscriptionKey", subscriptionKey }
  });
  routeDS = new atlas.source.DataSource();
  markerDS = new atlas.source.DataSource();
  popup = new atlas.Popup({ pixelOffset: [0, -10] });

  map.events.add("ready", () => {
    map.sources.add(routeDS); map.sources.add(markerDS);
    map.layers.add(new atlas.layer.LineLayer(routeDS, "originalRoute", {
      strokeColor: ["get", "color"], strokeWidth: 6,
      filter: ["==", ["get", "routeKind"], "original"]
    }));
    map.layers.add(new atlas.layer.LineLayer(routeDS, "altRoute", {
      strokeColor: ["get", "color"], strokeWidth: 4, strokeDashArray: [2, 2],
      filter: ["==", ["get", "routeKind"], "alternate"]
    }));
    map.layers.add(new atlas.layer.SymbolLayer(markerDS, "markerLayer", {
      iconOptions: { image: "pin-round-darkblue", anchor: "bottom" },
      textOptions: { textField: ["get", "title"], offset: [0, 1.2] }
    }));
    map.events.add("mousemove", ["originalRoute", "altRoute"], (e) => {
      if (e.shapes && e.shapes.length) {
        const p = e.shapes[0].getProperties();
        popup.setOptions({
          content: `<div style="padding:6px"><b>Safety:</b> ${p.level || "Safe"}<br><b>Unsafe spots nearby:</b> ${p.incidentCount ?? 0}</div>`,
          position: e.position
        });
        popup.open(map);
      }
    });
    map.events.add("mouseout", ["originalRoute", "altRoute"], () => popup.close());
  });

  $("routeBtn").onclick = onRoute;
  $("alternateRouteBtn").onclick = onAlternate;
  $("dayNightBtn").onclick = onDayNight;
  $("womenModeToggle").onchange = onWomenMode;
}

function colorByLevel(l) {
  if (l === "Unsafe") return "#E74C3C";
  if (l === "Moderate") return "#F1C40F";
  return "#2ECC71";
}

async function getCoords(place) {
  const q = place.trim();
  if (!q) return null;
  const local = areas.find(a => a.name.toLowerCase() === q.toLowerCase());
  if (local) return { lat: local.lat, lon: local.lon };
  const query = /coimbatore/i.test(q) ? q : q + ", Coimbatore";
  const r = await fetch(
    `https://atlas.microsoft.com/search/address/json?api-version=1.0&subscription-key=${subscriptionKey}` +
    `&countrySet=IN&lat=${COIMBATORE.lat}&lon=${COIMBATORE.lon}&radius=40000&query=${encodeURIComponent(query)}`
  );
  const d = await r.json();
  return d.results?.[0]?.position || null;
}

async function predictPoints(points) {
  const r = await api("/predict_batch", {
    method: "POST",
    body: JSON.stringify({ points, time_of_day: isDay ? "Afternoon" : "Night" })
  });
  if (!r.ok) return [];
  return (await r.json()).results || [];
}

async function fetchRoutes(src, dst, maxAlternatives = 0) {
  const url =
    `https://atlas.microsoft.com/route/directions/json?api-version=1.0&subscription-key=${subscriptionKey}` +
    `&query=${src.lat},${src.lon}:${dst.lat},${dst.lon}` +
    `&travelMode=car&routeType=fastest&maxAlternatives=${maxAlternatives}&alternativeRouteType=anyRoute`;
  const d = await (await fetch(url)).json();
  return d.routes || [];
}

async function fetchRouteVia(src, via, dst) {
  const url =
    `https://atlas.microsoft.com/route/directions/json?api-version=1.0&subscription-key=${subscriptionKey}` +
    `&query=${src.lat},${src.lon}:${via.lat},${via.lon}:${dst.lat},${dst.lon}`;
  const d = await (await fetch(url)).json();
  return d.routes?.[0] || null;
}

function buildDetourVias(routeObj) {
  const pts = routeObj.legs[0].points.map(p => [p.longitude, p.latitude]);
  const mid = pts[Math.floor(pts.length / 2)];
  const d = 0.012; // ~1.3 km, suits city-size routes
  return [
    { lat: mid[1] + d, lon: mid[0] }, { lat: mid[1] - d, lon: mid[0] },
    { lat: mid[1], lon: mid[0] + d }, { lat: mid[1], lon: mid[0] - d }
  ];
}

async function drawRoute(routeObj, routeKind) {
  const all = routeObj.legs[0].points.map(p => [p.longitude, p.latitude]);
  const step = Math.max(1, Math.floor(all.length / 80));          // ~80 segments max
  const pts = all.filter((_, i) => i % step === 0 || i === all.length - 1);

  let preds = [];
  if (isWomenModeOn) preds = await predictPoints(pts.map(p => ({ lat: p[1], lon: p[0] })));

  for (let i = 0; i < pts.length - 1; i++) {
    const out = preds[i] || {};
    const level = isWomenModeOn ? (out.res || "Safe") : "Safe";
    const color = isWomenModeOn ? colorByLevel(level) : (routeKind === "original" ? "#1565C0" : "#6A1B9A");
    routeDS.add(new atlas.data.Feature(
      new atlas.data.LineString([pts[i], pts[i + 1]]),
      { color, level, incidentCount: out.incident_count ?? 0, routeKind }
    ));
  }
  return all;
}

async function renderRoutes() {
  routeDS.clear(); markerDS.clear();
  const pts = await drawRoute(primaryRouteObj, "original");
  if (altRouteObj) await drawRoute(altRouteObj, "alternate");

  markerDS.add(new atlas.data.Feature(new atlas.data.Point([lastSource.lon, lastSource.lat]), { title: $("sourceInput").value }));
  markerDS.add(new atlas.data.Feature(new atlas.data.Point([lastDestination.lon, lastDestination.lat]), { title: $("destinationInput").value }));
  map.setCamera({ center: pts[Math.floor(pts.length / 2)], zoom: 12 });
}

async function onRoute() {
  const btn = $("routeBtn"); btn.disabled = true;
  try {
    const s = await getCoords($("sourceInput").value);
    const d = await getCoords($("destinationInput").value);
    if (!s || !d) return alert("Location not found. Pick an area from the list or type a clearer place name.");
    lastSource = s; lastDestination = d;
    const routes = await fetchRoutes(s, d, 0);
    if (!routes.length) return alert("No route found");
    primaryRouteObj = routes[0]; altRouteObj = null;
    await renderRoutes();
  } finally { btn.disabled = false; }
}

async function onAlternate() {
  if (!lastSource || !lastDestination) return alert("Generate route first");
  const btn = $("alternateRouteBtn"); btn.disabled = true;
  try {
    const az = await fetchRoutes(lastSource, lastDestination, 2);
    const candidates = az.slice(1);
    for (const via of buildDetourVias(primaryRouteObj)) {
      const detour = await fetchRouteVia(lastSource, via, lastDestination);
      if (detour) candidates.push(detour);
    }
    if (!candidates.length) return alert("No alternate route found");
    altRouteObj = candidates[0];
    await renderRoutes();
  } finally { btn.disabled = false; }
}

async function onDayNight() {
  isDay = !isDay;
  document.body.classList.toggle("night-ui", !isDay);
  $("dayNightBtn").textContent = isDay ? "Switch to Night Mode" : "Switch to Day Mode";
  if (primaryRouteObj) await renderRoutes();
}

async function onWomenMode() {
  isWomenModeOn = $("womenModeToggle").checked;
  if (primaryRouteObj) await renderRoutes();
}

start();
