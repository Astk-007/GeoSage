/* Dashboard charts and GIS overview. */
"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const charts = [];
  const themeColors = () => ({
    muted: getComputedStyle(document.documentElement).getPropertyValue("--muted").trim(),
    panel: getComputedStyle(document.documentElement).getPropertyValue("--panel").trim(),
  });
  const updateChartTheme = () => {
    const colors = themeColors();
    charts.forEach((chart) => {
      if (chart.options.plugins && chart.options.plugins.legend) {
        chart.options.plugins.legend.labels.color = colors.muted;
      }
      if (chart.options.scales) {
        Object.values(chart.options.scales).forEach((scale) => {
          scale.ticks.color = colors.muted;
          scale.grid.color = "rgba(128,145,165,.18)";
        });
      }
      chart.update("none");
    });
  };
  document.addEventListener("geosage:themechange", updateChartTheme);

  const fetchJson = async (url) => {
    const response = await fetch(url, { headers: { Accept: "application/json" } });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || `Request failed (${response.status}).`);
    }
    return data;
  };

  const chartRequest = fetchJson("/api/dashboard/charts");
  chartRequest.then((data) => {
    const trendCanvas = document.getElementById("trendChart");
    const priorityCanvas = document.getElementById("priorityChart");
    if (!window.Chart && (trendCanvas || priorityCanvas)) {
      throw new Error("Charts could not load because the chart library is unavailable.");
    }
    if (trendCanvas && data.trend.length) {
      charts.push(new Chart(trendCanvas, {
        type: "line",
        data: {
          labels: data.trend.map((item) => item.date),
          datasets: [{
            label: "Visual change %",
            data: data.trend.map((item) => item.change),
            borderColor: "#2ecc71",
            backgroundColor: "rgba(46,204,113,.15)",
            fill: true,
            tension: .3,
            pointRadius: 4,
            pointBackgroundColor: "#00a899",
          }],
        },
        options: {
          plugins: { legend: { labels: { color: themeColors().muted } } },
          scales: {
            x: { ticks: { color: themeColors().muted, font: { size: 10 } }, grid: { color: "rgba(128,145,165,.18)" } },
            y: { ticks: { color: themeColors().muted, callback: (value) => `${value}%` }, grid: { color: "rgba(128,145,165,.18)" }, beginAtZero: true },
          },
        },
      }));
    }

    if (priorityCanvas && data.priorities.total) {
      charts.push(new Chart(priorityCanvas, {
        type: "doughnut",
        data: {
          labels: ["Low", "Medium", "High"],
          datasets: [{
            data: [data.priorities.low, data.priorities.medium, data.priorities.high],
            backgroundColor: ["#2ecc71", "#f1c40f", "#e74c3c"],
            borderColor: themeColors().panel,
            borderWidth: 3,
          }],
        },
        options: {
          plugins: { legend: { labels: { color: themeColors().muted } } },
          cutout: "62%",
        },
      }));
    }
  }).catch((error) => {
    if (document.getElementById("trendChart") || document.getElementById("priorityChart")) {
      GeoSage.toast(error.message || "Dashboard charts could not be loaded.", "warning");
    }
  });

  const mapEl = document.getElementById("map-dashboard");
  if (!mapEl) return;
  const unlocated = document.getElementById("unlocated-list");

  fetchJson("/api/map/parcels").then((data) => {
    unlocated.replaceChildren();
    if (data.not_georeferenced.length) {
      data.not_georeferenced.forEach((parcel) => {
        const item = document.createElement("li");
        item.className = "py-1";
        item.textContent = `${parcel.name} — not georeferenced`;
        unlocated.appendChild(item);
      });
    } else {
      const item = document.createElement("li");
      item.className = "text-muted";
      item.textContent = "No unlocated parcels.";
      unlocated.appendChild(item);
    }

    if (!data.features.length) {
      mapEl.innerHTML = '<div class="empty-state"><i class="bi bi-map"></i>No georeferenced parcel coordinates or geographic boundaries are available to map.</div>';
      return;
    }
    if (!window.L) {
      mapEl.textContent = "Map viewer could not load. The stored coordinates and boundaries remain available in parcel details.";
      GeoSage.toast("The map library did not load.", "warning");
      return;
    }

    const map = L.map(mapEl, { scrollWheelZoom: false });
    const tileLayer = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);
    const fallback = document.createElement("div");
    fallback.className = "map-fallback";
    fallback.textContent = "Map tiles unavailable. Displaying saved coordinates and boundary shapes without a basemap.";
    fallback.hidden = true;
    fallback.setAttribute("role", "status");
    mapEl.appendChild(fallback);

    let tileErrors = 0;
    let hasLoadedTile = false;
    const showTileFallback = () => {
      if (!mapEl.isConnected) return;
      fallback.hidden = false;
      mapEl.classList.add("map-coordinate-only");
    };
    const restoreTileDisplay = () => {
      hasLoadedTile = true;
      tileErrors = 0;
      fallback.hidden = true;
      mapEl.classList.remove("map-coordinate-only");
    };
    tileLayer.on("tileload", () => {
      restoreTileDisplay();
    });
    tileLayer.on("tileerror", () => {
      tileErrors += 1;
      if (tileErrors >= 3) showTileFallback();
    });
    const retryTileRequests = () => tileLayer.redraw();
    window.addEventListener("online", retryTileRequests);
    window.setInterval(() => {
      if (!fallback.hidden && mapEl.isConnected) tileLayer.redraw();
    }, 15000);
    window.setTimeout(() => {
      if (!hasLoadedTile) showTileFallback();
    }, 5000);

    const bounds = L.latLngBounds([]);
    data.features.forEach((feature) => {
      const properties = feature.properties || {};
      if (!feature.geometry || !feature.geometry.type) return;
      let layer;
      if (feature.geometry.type === "Point") {
        const color = properties.latest_priority === "high" ? "#b42318"
          : properties.latest_priority === "medium" ? "#8d6700" : "#157a45";
        layer = L.circleMarker(
          [feature.geometry.coordinates[1], feature.geometry.coordinates[0]],
          { radius: 8, color, fillColor: color, fillOpacity: .58, weight: 2 }
        ).addTo(map);
        bounds.extend(layer.getLatLng());
      } else if (feature.geometry.type === "Polygon") {
        layer = L.geoJSON(feature, {
          style: { color: "#087c86", fillColor: "#00a899", fillOpacity: .16, weight: 2 },
        }).addTo(map);
        bounds.extend(layer.getBounds());
      } else {
        return;
      }

      const popup = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = properties.name || properties.parcel_name || "Saved boundary";
      popup.appendChild(title);
      const detail = document.createElement("div");
      if (properties.kind === "boundary") {
        detail.textContent = `${properties.source || "Boundary"} · potential boundary screening only`;
      } else {
        detail.textContent = [
          properties.location || "Location text not recorded",
          `Comparisons: ${properties.analysis_count ?? 0}`,
          properties.latest_change !== null && properties.latest_change !== undefined
            ? `Latest visual change: ${properties.latest_change}%`
            : "No comparison result yet"
        ].join(" · ");
      }
      popup.appendChild(detail);
      if (properties.kind === "parcel") {
        const link = document.createElement("a");
        link.href = `/parcels/${encodeURIComponent(properties.id)}`;
        link.textContent = "Open parcel";
        popup.appendChild(link);
      }
      layer.bindPopup(popup);
    });

    if (bounds.isValid()) map.fitBounds(bounds, { padding: [30, 30], maxZoom: 14 });
    window.setTimeout(() => map.invalidateSize(), 100);
  }).catch((error) => {
    mapEl.textContent = "Map data could not be loaded. Please reload the page or check the connection to the local server.";
    if (unlocated) {
      unlocated.textContent = "Parcel location data is temporarily unavailable.";
    }
    GeoSage.toast(error.message || "Map data could not be loaded.", "danger");
  });
});
