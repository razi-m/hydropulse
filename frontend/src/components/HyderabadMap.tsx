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
  WardMetric,
} from '../types/water';

interface HyderabadMapProps {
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
      .catch(() => {});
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
    }).addTo(map);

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
        const tierLabel =
          tier === 'critical'
            ? 'RED · LESS WATER / CRITICAL'
            : tier === 'watch'
            ? 'AMBER · WATCH'
            : 'GREEN · MORE WATER / HEALTHY';

        layerObj.bindTooltip(
          `<div class="jd-tooltip">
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
          `<div class="jd-tooltip"><div class="jd-tt-zone">${st.agency}</div><div class="jd-tt-name">${st.name}</div><div class="jd-tt-grid"><span>Depth: <b>${st.latestDepthM} m</b></span><span>Trend: <b>${st.trend}</b></span></div></div>`,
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
          `<div class="jd-tooltip"><div class="jd-tt-zone">Borewell ${bw.code} · ${bw.wardName}</div><div class="jd-tt-name">${bw.tier} Failure Risk (${bw.riskScore}%)</div><div class="jd-tt-grid"><span>Yield: <b>${bw.yieldLpm}/${bw.expectedYieldLpm} LPM</b></span><span>Pump: <b>${bw.pumpingHoursPerDay} h/d</b></span></div></div>`,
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
        duration: 0.75,
      });
    }
  }, [selectedWard, mapReady]);

  const legendText = useMemo(() => {
    if (layer === 'recharge') return ['LOWER RECHARGE', 'HIGH RECHARGE POTENTIAL'];
    if (layer === 'wsi') return ['SEVERE WATER DEFICIT (RED)', 'SURPLUS / BALANCED (GREEN)'];
    if (layer === 'borewell') return ['HIGH FAILURE RISK (RED)', 'LOW RISK / SAFE (GREEN)'];
    return ['LESS WATER / CRITICAL (RED)', 'MORE WATER / HEALTHY (GREEN)'];
  }, [layer]);

  return (
    <div className="leafletWrap">
      <div ref={containerRef} className="leafletCanvas" />
      <div className="mapLegend">
        <span>{legendText[0]}</span>
        <i className={layer === 'recharge' ? 'rechargeRamp' : 'ragRamp'} />
        <span>{legendText[1]}</span>
      </div>
      <div className="mapCreditBadge">
        145 GHMC WARDS · HYDERABAD GEOJSON (DATAMEET/OSM) + ILLUSTRATIVE WATER LAYER
      </div>
    </div>
  );
}
