import { demoMapStations, demoWardRain, exploitationClasses } from '../demo/data';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { ChevronUp } from 'lucide-react';
import L from 'leaflet';
import { BOREWELL_SAMPLES, getTierFromScore, MONITORING_STATIONS } from '../data/hyderabadEngine';
import { distanceKm, formatRainDay, GRID_SUPPORT_KM, missingRainColor, rainAmount, rainClassLabels, rainClassPreview,
  rainColors, rainfallColor, rainKind, unsupportedWardColor, wardLayerScore, wardScoreColor, wardScoreGradient,
  type RainPeriod, type RainSample } from '../data/rainfallPresentation';
import type { ForecastHorizon, MapLayerMode, RiskTierFilter, WardMetric } from '../types/water';

type WardFeature = GeoJSON.Feature<GeoJSON.Geometry, WardMetric>;
interface HyderabadMapProps {
  expanded: boolean;
  selectedWard: WardMetric;
  onSelectWard: (ward: WardMetric) => void;
  layer: MapLayerMode;
  horizon: ForecastHorizon;
  tierFilter: RiskTierFilter;
  showBorewells: boolean;
  showStations: boolean;
  showZones: boolean;
  showPoint: boolean;
  grid?: [number, number];
  supported: ReadonlySet<string>;
  sample: RainSample | null;
  thresholds: number[];
  period: RainPeriod;
  initialWard?: WardMetric;
  demo?: boolean;
  children?: ReactNode;
}

const scoreLabels = {
  exploitation: 'Groundwater exploitation',
  availability: 'Water availability', wsi: 'Supply adequacy',
  borewell: 'Borewell resilience', recharge: 'Recharge potential', rainfall: 'Rainfall',
};
const horizonLabels = { current: 'Now', '7d': '7 days', '15d': '15 days', '30d': '30 days' };
const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function wardStyle(ward: WardMetric | undefined, props: HyderabadMapProps): L.PathOptions {
  const { layer, horizon, selectedWard, tierFilter, supported, sample, thresholds } = props;
  const selected = ward?.id === selectedWard.id;
  const outline = { color: '#14282c', weight: selected ? 3 : .6, opacity: selected ? 1 : .5 };
  if (!ward) return { ...outline, fillColor: unsupportedWardColor, fillOpacity: .18 };
  if (layer === 'rainfall') {
    if (props.demo && sample && sample.value !== null && !supported.has(ward.id)) {
      return { ...outline, fillColor: rainfallColor(demoWardRain(sample.value, ward), thresholds), fillOpacity: selected ? .92 : .6 };
    }
    if (!sample || !supported.has(ward.id)) return { ...outline, fillColor: unsupportedWardColor, fillOpacity: selected ? .4 : .18 };
    return { ...outline, fillColor: rainfallColor(sample.value, thresholds), fillOpacity: selected ? .92 : .68 };
  }
  const score = wardLayerScore(ward, layer, horizon);
  const matches = tierFilter === 'all' || (score !== null && tierFilter === getTierFromScore(score));
  return {
    ...outline, opacity: selected ? 1 : matches ? .55 : .2,
    fillColor: wardScoreColor(score), fillOpacity: selected ? .95 : matches ? .8 : .08,
  };
}
function popup(lines: string[]) {
  const element = document.createElement('div');
  element.className = 'mapTip';
  for (const [index, text] of lines.entries()) {
    const line = document.createElement(index === 0 ? 'strong' : 'span');
    line.textContent = text;
    element.append(line);
  }
  return element;
}
function wardTip(ward: WardMetric, props: HyderabadMapProps) {
  const place = ward.zone + ' · Ward ' + ward.wardNo;
  if (props.layer !== 'rainfall') {
    const score = wardLayerScore(ward, props.layer, props.horizon);
    return popup([ward.name, place,
      scoreLabels[props.layer] + ' · ' + (score === null ? 'Unavailable' : score + '/100'),
      'Horizon: ' + horizonLabels[props.horizon] + ' · no measurement date',
      'Illustrative ward scenario, not an observation']);
  }
  const { sample, grid, supported, period } = props;
  if (!sample || !grid) return popup([ward.name, place, 'Rainfall unavailable']);
  const layerName = period === 'week' ? 'Rainfall, 7-day total' : 'Rainfall, daily';
  if (props.demo && !supported.has(ward.id) && sample.value !== null) {
    return popup([ward.name, place, layerName + ' · ' + demoWardRain(sample.value, ward) + ' mm',
      formatRainDay(sample.date) + ' IST', 'Demonstration estimate · synthetic spread from the grid point']);
  }
  if (!supported.has(ward.id)) {
    return popup([ward.name, place, layerName + ' · No supported ward estimate', formatRainDay(sample.date) + ' IST',
      'No returned grid point within ' + GRID_SUPPORT_KM + ' km of the ward centre']);
  }
  return popup([ward.name, place, layerName + ' · ' + rainAmount(sample, period),
    formatRainDay(sample.date) + ' IST · ' + rainKind(sample, period),
    'Open-Meteo grid-model estimate, not a gauge reading',
    'Shared by ' + supported.size + ' wards · point ' + distanceKm([ward.lat, ward.lng], grid).toFixed(1) + ' km from ward centre']);
}

function Legend({ layer, thresholds, period, sharedCount, hasSample, showStations, showBorewells, showPoint, demo }: {
  demo?: boolean;
  layer: MapLayerMode; thresholds: number[]; period: RainPeriod; sharedCount: number; hasSample: boolean;
  showStations: boolean; showBorewells: boolean; showPoint: boolean;
}) {
  const rainfall = layer === 'rainfall';
  return <details className="atlasLegend">
    <summary><ChevronUp size={14} aria-hidden="true"/>Legend
      <span aria-hidden="true" className="mapLegendRamp" style={{ background: rainfall ? rainClassPreview : wardScoreGradient }}/></summary>
    {rainfall ? <>
      <p>{period === 'week' ? 'Rainfall, mm over 7 days' : 'Rainfall, mm per day'} · Open-Meteo grid-model estimate</p>
      <ul>
        {rainClassLabels(thresholds).map((label, i) => <li key={i}><i style={{background:rainColors[i]}}/>{label}</li>)}
        {!thresholds.length && <li>No positive classes: the past model days hold no wet value to set thresholds.</li>}
        <li><i style={{background:missingRainColor}}/>Reading unavailable or unclassified</li>
        {demo ? <li>Wards away from the grid point show a synthetic demonstration spread</li> :
          <li><i style={{background:unsupportedWardColor}}/>No supported ward estimate</li>}
        {showPoint && hasSample && <li><i className="legendPoint"/>Returned grid point</li>}
      </ul>
      <small>{sharedCount} ward centres within {GRID_SUPPORT_KM} km share one estimate; they are not separate observations.
        Wet thresholds are the 12.5, 25, 50, 75 and 87.5 percentiles of wet past model values in this series. They are not warning levels.</small>
    </> : layer === 'exploitation' ? <>
      <p>Stage of extraction · demonstration categories by ward</p>
      <ul>{exploitationClasses.map(item => <li key={item.name}><i style={{background:wardScoreColor(item.score)}}/>{item.name} · {item.range}</li>)}</ul>
    </> : <>
      <p>{scoreLabels[layer]} · illustrative score</p>
      <span aria-hidden="true" className="mapLegendRamp mapLegendFull" style={{ background: wardScoreGradient }}/>
      <div className="mapScaleLabels"><span>0 · Lower</span><span>50</span><span>100 · Higher</span></div>
      <ul><li><i style={{background:missingRainColor}}/>Unavailable</li></ul>
    </>}
    {(showStations || showBorewells) && <ul>
      {showStations && <li><i className="legendStation"/>Illustrative station marker</li>}
      {showBorewells && <li><i className="legendWell"/>Illustrative borewell marker</li>}
    </ul>}
  </details>;
}

export function HyderabadMap(props: HyderabadMapProps) {
  const { expanded, selectedWard, layer, horizon, tierFilter, showBorewells, showStations, showZones, showPoint,
    grid, supported, sample, thresholds, period, initialWard, children, demo } = props;
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const tileRef = useRef<L.TileLayer | null>(null);
  const wardLayer = useRef<L.GeoJSON | null>(null);
  const zoneLayer = useRef<L.GeoJSON | null>(null);
  const directSelection = useRef<string | null>(null);
  const initialCenter = useRef(initialWard);
  const current = useRef(props);
  current.current = props;
  const [geometry, setGeometry] = useState<{ wards?: GeoJSON.FeatureCollection; zones?: GeoJSON.FeatureCollection }>({});
  const [geometryAttempt, setGeometryAttempt] = useState(0);
  const [boundaryError, setBoundaryError] = useState(false);
  const [tilesFailed, setTilesFailed] = useState(false);
  const [wheelEnabled, setWheelEnabled] = useState(false);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setBoundaryError(false);
    for (const kind of ['wards', 'zones'] as const) {
      fetch('/data/hyderabad-' + kind + '.geojson', { signal:controller.signal }).then(response => {
        if (!response.ok) throw new Error('Map geometry unavailable');
        return response.json();
      }).then(data => {
        if (!controller.signal.aborted) setGeometry(existing => existing[kind] ? existing : { ...existing, [kind]:data });
      }).catch(() => { if (!controller.signal.aborted) setBoundaryError(true); });
    }
    return () => controller.abort();
  }, [geometryAttempt]);

  useEffect(() => {
    const element = containerRef.current;
    if (!element) return;
    const ward = initialCenter.current;
    const still = reducedMotion();
    const map = L.map(element, { center: ward ? [ward.lat, ward.lng] : [17.405,78.462],
      zoom: ward ? 12.25 : 11.25, zoomSnap:.25, minZoom:9, maxZoom:16, zoomControl:false, scrollWheelZoom:false,
      zoomAnimation:!still, fadeAnimation:!still, markerZoomAnimation:!still });
    mapRef.current = map;
    L.control.zoom({ position:'bottomright' }).addTo(map);
    const tileLayer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors | GHMC Boundaries (DataMeet)',
      maxZoom:19, className:'paperTiles',
    }).on('tileerror', () => setTilesFailed(true)).on('tileload', () => setTilesFailed(false)).addTo(map);
    tileRef.current = tileLayer;
    const engage = () => { map.scrollWheelZoom.enable(); setWheelEnabled(true); };
    const release = () => { map.scrollWheelZoom.disable(); setWheelEnabled(false); };
    map.on('click', engage);
    element.addEventListener('pointerleave', release);
    let frame = 0;
    const resize = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => map.invalidateSize({ animate:false, pan:true }));
    };
    const observer = new ResizeObserver(resize);
    observer.observe(element);
    window.addEventListener('orientationchange', resize);
    resize();
    setReady(true);
    return () => {
      observer.disconnect();
      window.removeEventListener('orientationchange', resize);
      cancelAnimationFrame(frame);
      element.removeEventListener('pointerleave', release);
      tileLayer.off();
      map.remove();
      mapRef.current = null;
      tileRef.current = null;
    };
  }, []);

  // Entering or leaving fullscreen: measure after the new layout has settled, keeping the centre.
  useEffect(() => {
    if (!ready) return;
    let frame = 0;
    const settle = () => mapRef.current?.invalidateSize({ animate:false, pan:true });
    const start = requestAnimationFrame(() => { frame = requestAnimationFrame(settle); });
    const late = window.setTimeout(settle, 240);
    return () => { cancelAnimationFrame(start); cancelAnimationFrame(frame); window.clearTimeout(late); };
  }, [expanded, ready]);

  // The polygons are created once per geometry load; state changes only restyle them.
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !geometry.wards) return;
    const wards = L.geoJSON(geometry.wards, {
      style: feature => wardStyle(feature?.properties, current.current),
      onEachFeature: (feature, vector) => {
        const ward = feature.properties as WardMetric;
        vector.bindTooltip(() => wardTip(ward, current.current), { sticky:true, direction:'top', className:'jd-leaflet-tooltip' });
        // Near the top edge the label opens below the pointer, so the map frame does not clip it.
        vector.on('mouseover mousemove click', event => {
          const tip = vector.getTooltip();
          const direction = (event as L.LeafletMouseEvent).containerPoint.y < 150 ? 'bottom' : 'top';
          if (tip && tip.options.direction !== direction) { tip.options.direction = direction; tip.update(); }
        });
        vector.on('click', () => {
          if (ward.id !== current.current.selectedWard.id) directSelection.current = ward.id;
          current.current.onSelectWard(ward);
        });
        (vector as L.Path).on('mouseover', () => (vector as L.Path).setStyle({ weight:2.6, opacity:1 }));
        (vector as L.Path).on('mouseout', () => (vector as L.Path).setStyle(wardStyle(ward, current.current)));
      },
    }).addTo(map);
    wardLayer.current = wards;
    zoneLayer.current?.bringToFront();
    return () => { wards.remove(); wardLayer.current = null; };
  }, [geometry.wards, ready]);

  useEffect(() => {
    let selected: L.Path | undefined;
    wardLayer.current?.eachLayer(vector => {
      const shape = vector as L.Path & { feature: WardFeature };
      shape.setStyle(wardStyle(shape.feature.properties, current.current));
      if (shape.feature.properties.id === current.current.selectedWard.id) selected = shape;
      if (shape.isTooltipOpen()) shape.setTooltipContent(wardTip(shape.feature.properties, current.current));
    });
    selected?.bringToFront();
    zoneLayer.current?.bringToFront();
  }, [geometry.wards, ready, layer, horizon, tierFilter, selectedWard.id, supported, sample, thresholds, period, showZones]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !geometry.zones || !showZones) return;
    const zones = L.geoJSON(geometry.zones, { interactive:false, style:{
      fill:false, color:'#14282c', weight:1.8, dashArray:'7 5', opacity:.85,
    }}).addTo(map);
    zoneLayer.current = zones;
    return () => { zones.remove(); zoneLayer.current = null; };
  }, [geometry.zones, ready, showZones]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const groups = L.layerGroup().addTo(map);
    if (showStations) for (const station of demo ? demoMapStations() : MONITORING_STATIONS) {
      L.circleMarker([station.lat, station.lng], { radius:6, color:'#14282c', weight:1.5, dashArray:'3 3',
        fillColor:'#f4ead3', fillOpacity:.95, className:'illustrativeStation' })
        .bindTooltip(popup([station.name, 'Illustrative station marker · position not real',
          'Example depth ' + station.latestDepthM + ' m below ground', 'No measurement date · not an observation']),
        { className:'jd-leaflet-tooltip' }).addTo(groups);
    }
    if (showBorewells) for (const well of BOREWELL_SAMPLES) {
      L.circleMarker([well.lat, well.lng], { radius:6, color:'#14282c', weight:1.5, dashArray:'3 3',
        fillColor:'#375166', fillOpacity:.9, className:'illustrativeWell' })
        .bindTooltip(popup([well.wardName, 'Illustrative borewell ' + well.code + ' · position not real',
          'Example risk score ' + well.riskScore + '%', 'Not an observation']), { className:'jd-leaflet-tooltip' }).addTo(groups);
    }
    return () => { groups.remove(); };
  }, [ready, showStations, showBorewells, demo]);

  const sampleColor = rainfallColor(sample?.value ?? null, thresholds);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || layer !== 'rainfall' || !showPoint || !grid || !sample) return;
    const point = L.circleMarker(grid, { radius:9, color:'#14282c', weight:2.5, fillColor:sampleColor, fillOpacity:1,
      className:'hybridRainPoint' }).bindTooltip(popup([
        'Open-Meteo grid point',
        (period === 'week' ? 'Rainfall, 7-day total · ' : 'Rainfall, daily · ') + rainAmount(sample, period),
        formatRainDay(sample.date) + ' IST · ' + rainKind(sample, period),
        'Grid-model estimate, not a gauge reading',
        'Grid-cell centre ' + grid[0].toFixed(3) + '°, ' + grid[1].toFixed(3) + '°',
      ]), {className:'jd-leaflet-tooltip', direction:'top'}).addTo(map);
    return () => { point.remove(); };
  }, [ready, layer, showPoint, grid, sample, sampleColor, period]);

  const previous = useRef(selectedWard.id);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || selectedWard.id === previous.current) return;
    previous.current = selectedWard.id;
    const direct = directSelection.current === selectedWard.id;
    directSelection.current = null;
    if (direct) return;
    const center: L.LatLngExpression = [selectedWard.lat, selectedWard.lng];
    const zoom = Math.max(map.getZoom(), 12.5);
    if (reducedMotion()) map.setView(center, zoom, { animate:false });
    else map.flyTo(center, zoom, { animate:true, duration:.8 });
  }, [selectedWard, ready]);

  return <div className="leafletWrap">
    <div ref={containerRef} className="leafletCanvas" role="region" aria-label="Hyderabad ward map" aria-describedby="map-wheel-instructions"/>
    <span className="mapWheelHint" id="map-wheel-instructions">{wheelEnabled ? 'Scroll zoom enabled' : 'Click map to enable scroll zoom'}</span>
    <div className="mapNotices">
      {children}
      {boundaryError && <div className="mapNotice" role="status"><strong>Boundary files unavailable</strong>
        <button type="button" onClick={() => setGeometryAttempt(attempt => attempt + 1)}>Retry boundaries</button></div>}
      {tilesFailed && <div className="mapNotice atlasMapStatus" role="status"><span>Some basemap tiles unavailable</span>
        <button type="button" onClick={() => { setTilesFailed(false); tileRef.current?.redraw(); }}>Retry basemap</button></div>}
    </div>
    <Legend layer={layer} thresholds={thresholds} period={period} sharedCount={supported.size} hasSample={!!grid && !!sample}
      showStations={showStations} showBorewells={showBorewells} showPoint={showPoint} demo={demo}/>
  </div>;
}
