import { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import {
  BOREWELL_SAMPLES,
  getColorForScore,
  getTierFromScore,
  getWardScoreForLayer,
  MONITORING_STATIONS,
} from '../data/hyderabadEngine';
import {
  ForecastHorizon,
  MapLayerMode,
  RiskTierFilter,
  WardMetric, WeatherSnapshot,
} from '../types/water';

const rainColors = ['#ad5148','#cc894e','#ddc067','#9ebb78','#35745e'];
const missingColor = '#89908c';

interface HyderabadMapProps {
  weather: WeatherSnapshot;
  expanded: boolean;
  active: boolean;
  selectedWard: WardMetric;
  onSelectWard: (ward: WardMetric) => void;
  layer: MapLayerMode;
  horizon: ForecastHorizon;
  tierFilter: RiskTierFilter;
  showBorewells: boolean;
  showStations: boolean;
  showZones: boolean;
}

export function HyderabadMap({
  weather, expanded, active,
  selectedWard,
  onSelectWard,
  layer,
  horizon,
  tierFilter,
  showBorewells,
  showStations,
  showZones,
}: HyderabadMapProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const wardsLayerRef = useRef<L.GeoJSON | null>(null);
  const zonesLayerRef = useRef<L.GeoJSON | null>(null);
  const markersGroupRef = useRef<L.LayerGroup | null>(null);

  const [wardsGeo, setWardsGeo] = useState<GeoJSON.FeatureCollection | null>(null);
  const [zonesGeo, setZonesGeo] = useState<GeoJSON.FeatureCollection | null>(null);
  const [mapReady, setMapReady] = useState(false);

  const [boundaryError, setBoundaryError] = useState(false);
  const [tileError, setTileError] = useState(false);
  const [date, setDate] = useState('');
  const days = weather.rainDays ?? [];
  const day = days.find(entry => entry.date === date) ?? days.filter(entry => !entry.forecast).slice(-1)[0];
  const wet = useMemo(() => (weather.rainDays ?? []).filter(entry => !entry.forecast && entry.value !== null && entry.value > 0)
    .map(entry => entry.value as number).sort((a, b) => a - b), [weather.rainDays]);
  const cuts = [0.25,0.5,0.75].map(q => wet[Math.max(0, Math.ceil(wet.length*q)-1)]);
  const value = day?.value ?? null;
  const rainColor = value === null ? missingColor : value === 0 ? rainColors[0] :
    !wet.length ? missingColor : rainColors[1 + cuts.filter(limit => value > limit).length];
  useEffect(() => {
    if (!active) return;
    const handle = requestAnimationFrame(() => mapRef.current?.invalidateSize({animate:false,pan:false}));
    return () => cancelAnimationFrame(handle);
  }, [expanded, active]);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || layer !== 'rainfall' || !weather.grid || !day) return;
    const marker = L.circleMarker(weather.grid, {radius:10,color:'#253a32',weight:2,fillColor:rainColor,fillOpacity:1})
      .bindTooltip('Hyderabad model grid · ' + day.date + ' · ' + (value === null ? 'No data' : value + ' mm')).addTo(map);
    return () => { marker.remove(); };
  }, [mapReady,layer,weather.grid,day,value,rainColor]);

  // Load processed GHMC GeoJSON files once
  useEffect(() => {
    let active = true;
    Promise.all([
      fetch('/data/hyderabad-wards.geojson').then((r) => r.json()),
      fetch('/data/hyderabad-zones.geojson').then((r) => r.json()),
    ])
      .then(([w, z]) => {
        if (!active) return;
        setWardsGeo(w);
        setZonesGeo(z);
      })
      .catch(() => { if (active) setBoundaryError(true); });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const element = containerRef.current;
    if (!map || !element || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(() => map.invalidateSize({ animate: true }));
    observer.observe(element);
    return () => observer.disconnect();
  }, [mapReady]);

  // Initialize Leaflet map once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [17.405, 78.462],
      zoom: 11.3,
      minZoom: 10,
      maxZoom: 16,
      zoomControl: false,
      attributionControl: true,
    });

    L.control.zoom({ position: 'topright' }).addTo(map);

    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors | GHMC Boundaries (DataMeet)',
      maxZoom: 19,
      className: 'jd-dark-osm-tiles',
    }).on('tileerror', () => setTileError(true)).addTo(map);

    markersGroupRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;
    setMapReady(true);

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Style & bind all 145 GHMC wards whenever layer/horizon/filter/selectedWard changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !wardsGeo) return;

    if (wardsLayerRef.current) {
      map.removeLayer(wardsLayerRef.current);
    }

    const geoLayer = L.geoJSON(wardsGeo, {
      style: (feature) => {
        const props = feature?.properties as WardMetric | undefined;
        if (!props) {
          return { fillColor: '#b8a85d', fillOpacity: 0.3, color: '#1c393f', weight: 1 };
        }
        const score = getWardScoreForLayer(props, layer, horizon);
        const tier = getTierFromScore(score);
        if (layer === 'rainfall') return { fillColor: '#c4c8be', fillOpacity:0.22, color:'#74877a', weight:0.8 };
        const isSelected = props.id === selectedWard.id;
        const matchesFilter = tierFilter === 'all' || tierFilter === tier;

        return {
          fillColor: getColorForScore(score, layer),
          fillOpacity: isSelected ? 0.78 : matchesFilter ? 0.56 : 0.1,
          color: isSelected ? '#f7e5c1' : matchesFilter ? '#1c393f' : '#52686a',
          weight: isSelected ? 3 : matchesFilter ? 0.9 : 0.4,
          opacity: isSelected ? 1 : matchesFilter ? 0.65 : 0.25,
        };
      },
      onEachFeature: (feature, layerObj) => {
        const props = feature.properties as WardMetric;
        const score = getWardScoreForLayer(props, layer, horizon);
        const tier = getTierFromScore(score);
        const tierLabel = 'Illustrative ' + tier + ' tier';
        layerObj.bindTooltip(
          layer === 'rainfall' ? props.name + ' · No ward rainfall measurement' : `<div class="jd-tooltip">
            <div class="jd-tt-zone">${props.zone} · Ward ${props.wardNo}</div>
            <div class="jd-tt-name">${props.name}</div>
            <div class="jd-tt-badge ${tier}">${tierLabel}</div>
            <div class="jd-tt-grid">
              <span>Health: <b>${props.waterHealth}/100</b></span>
              <span>Depth: <b>${
                horizon === '30d'
                  ? props.proj30d
                  : horizon === '15d'
                  ? props.proj15d
                  : horizon === '7d'
                  ? props.proj7d
                  : props.depthM
              } m</b></span>
              <span>WSI: <b>${horizon === '30d' ? props.wsi30d : props.wsi}%</b></span>
              <span>BW Risk: <b>${props.borewellRisk}%</b></span>
            </div>
          </div>`,
          { sticky: true, direction: 'top', className: 'jd-leaflet-tooltip' }
        );

        layerObj.on({
          click: () => {
            onSelectWard(props);
          },
          mouseover: (e) => {
            const target = e.target as L.Path;
            target.setStyle({ weight: 2.4, color: '#f7e5c1', fillOpacity: 0.78 });
          },
          mouseout: () => {
            geoLayer.resetStyle(layerObj);
          },
        });
      },
    }).addTo(map);

    wardsLayerRef.current = geoLayer;

    // Keep zones overlay on top if enabled
    if (zonesLayerRef.current) {
      zonesLayerRef.current.bringToFront();
    }
  }, [wardsGeo, mapReady, layer, horizon, tierFilter, selectedWard.id, onSelectWard]);

  // GHMC Zone outlines
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !zonesGeo) return;

    if (zonesLayerRef.current) {
      map.removeLayer(zonesLayerRef.current);
      zonesLayerRef.current = null;
    }

    if (!showZones) return;

    const zLayer = L.geoJSON(zonesGeo, {
      interactive: false,
      style: {
        fillOpacity: 0,
        color: '#1c393f',
        weight: 2,
        dashArray: '6 5',
        opacity: 0.7,
      },
    }).addTo(map);

    zonesLayerRef.current = zLayer;
  }, [zonesGeo, mapReady, showZones]);

  // Borewells & Reference Monitoring Station markers
  useEffect(() => {
    const group = markersGroupRef.current;
    if (!group || !mapReady) return;
    group.clearLayers();

    if (showStations) {
      MONITORING_STATIONS.forEach((st) => {
        const marker = L.circleMarker([st.lat, st.lng], {
          radius: 6,
          color: '#f7e5c1',
          weight: 2,
          fillColor: '#b8a85d',
          fillOpacity: 0.95,
        });
        marker.bindTooltip(
          `<div class="jd-tooltip"><div class="jd-tt-zone">Demo station · ${st.agency}</div><div class="jd-tt-name">${st.name}</div><div class="jd-tt-grid"><span>Depth: <b>${st.latestDepthM} m</b></span><span>Trend: <b>${st.trend}</b></span></div></div>`,
          { className: 'jd-leaflet-tooltip' }
        );
        marker.addTo(group);
      });
    }

    if (showBorewells) {
      BOREWELL_SAMPLES.forEach((bw) => {
        const col =
          bw.tier === 'High' ? '#1c393f' : bw.tier === 'Medium' ? '#b8a85d' : '#687c72';
        const marker = L.circleMarker([bw.lat, bw.lng], {
          radius: 7,
          color: '#f7e5c1',
          weight: 2,
          fillColor: col,
          fillOpacity: 0.95,
        });
        marker.bindTooltip(
          `<div class="jd-tooltip"><div class="jd-tt-zone">Demo borewell ${bw.code} · ${bw.wardName}</div><div class="jd-tt-name">${bw.tier} Failure Risk (${bw.riskScore}%)</div><div class="jd-tt-grid"><span>Yield: <b>${bw.yieldLpm}/${bw.expectedYieldLpm} LPM</b></span><span>Pump: <b>${bw.pumpingHoursPerDay} h/d</b></span></div></div>`,
          { className: 'jd-leaflet-tooltip' }
        );
        marker.addTo(group);
      });
    }
  }, [mapReady, showBorewells, showStations]);

  // Gently pan to selected ward when changed via search or quick chips
  const prevIdRef = useRef<string>(selectedWard.id);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    if (prevIdRef.current !== selectedWard.id) {
      prevIdRef.current = selectedWard.id;
      map.flyTo([selectedWard.lat, selectedWard.lng], Math.max(map.getZoom(), 12.2), {
        animate: !window.matchMedia('(prefers-reduced-motion: reduce)').matches, duration: 0.55,
      });
    }
  }, [selectedWard, mapReady]);

  const stops = layer === 'recharge' ? [0,50,70] : [0,32,42,53,65,76];
  const colors = layer === 'rainfall' ? rainColors : stops.map(score => getColorForScore(score,layer));
  return <div className="leafletWrap">
    <div ref={containerRef} className="leafletCanvas" aria-label="Hyderabad ward map"/>
    {layer === 'rainfall' && <div className="rainPeriod">{days.length ? <label>Daily rainfall <select aria-label="Rainfall date" value={day?.date} onChange={e => setDate(e.target.value)}>
      {days.map(row => <option key={row.date} value={row.date}>{row.date} · {row.forecast ? 'forecast' : 'model estimate'}</option>)}</select><span>{value === null ? 'No reading' : value + ' mm'} · One model grid point</span></label> :
      <span>{weather.fetchedAt === 'Loading' ? 'Loading Hyderabad rainfall…' : 'Rainfall unavailable · No verified grid sample'}</span>}</div>}
    <details className="atlasLegend"><summary>Legend <span aria-hidden="true" className="swatches">{colors.map(c=><i key={c} style={{background:c}}/>)}</span></summary>
      {layer === 'rainfall' ? <><p>Open-Meteo · daily model grid estimate, mm (IST). Best Match uses global weather models for Hyderabad. Cell spacing varies by model and is unavailable for this sample. {weather.grid && <>Returned point {weather.grid[0].toFixed(3)}° N, {weather.grid[1].toFixed(3)}° E. </>}Ward rainfall is unavailable.</p>
        <p>Red = 0 mm. Positive totals use wet-day quartiles of the previous 30 model days.</p>
        {wet.length > 0 && <p>Orange ≤ {cuts[0]} · Yellow ≤ {cuts[1]} · Light green ≤ {cuts[2]} · Deep green above {cuts[2]} mm.</p>}
        <p>Gray = missing or insufficient reference.</p></> : <p>Illustrative {layer} score, 0–100. Swatches begin at {stops.join(', ')} respectively.</p>}
    </details>
    {(boundaryError || tileError) && <span role="status" className="atlasMapStatus">{boundaryError ? 'Boundary files unavailable' : 'Some basemap tiles unavailable'}</span>}
  </div>;
}
