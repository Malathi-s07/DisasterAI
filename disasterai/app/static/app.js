(() => {
  let currentAssessmentId = null;
  let map = null;
  let geoLayer = null;

  function initMap() {
    if (typeof L === "undefined") return;
    map = L.map("tactical-map").setView([13.0827, 80.2707], 15);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);
  }

  function tierColor(tier) {
    switch (tier) {
      case "CRITICAL": return "#ef4444";
      case "HIGH": return "#f97316";
      case "MEDIUM": return "#eab308";
      default: return "#22c55e";
    }
  }

  function drawDamageChart(breakdown) {
    const canvas = document.getElementById("damage-chart");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const labels = ["NO_DAMAGE", "MINOR", "MAJOR", "DESTROYED"];
    const colors = ["#22c55e", "#eab308", "#f97316", "#ef4444"];
    const values = labels.map((k) => Number(breakdown?.[k] || 0));
    const maxVal = Math.max(1, ...values);

    const barW = 54;
    const gap = 28;
    const startX = 28;
    const baseY = h - 32;
    const maxBarH = h - 60;

    labels.forEach((lbl, i) => {
      const val = values[i];
      const barH = (val / maxVal) * maxBarH;
      const x = startX + i * (barW + gap);
      const y = baseY - barH;

      ctx.fillStyle = colors[i];
      ctx.fillRect(x, y, barW, barH);

      ctx.fillStyle = "#f9fafb";
      ctx.font = "bold 12px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(String(val), x + barW / 2, y - 6);

      ctx.fillStyle = "#9ca3af";
      ctx.font = "10px sans-serif";
      ctx.fillText(lbl.replace("_", " "), x + barW / 2, baseY + 16);
    });
  }

  function renderAssessment(data) {
    currentAssessmentId = data.assessment_id;
    document.getElementById("active-assessment-id").textContent = data.assessment_id;
    document.getElementById("export-csv-btn").disabled = false;
    document.getElementById("export-geojson-btn").disabled = false;

    // Agent pipeline status
    const completed = new Set((data.agent_trace || []).map((t) => t.agent));
    document.querySelectorAll(".agent-step").forEach((el) => {
      const agent = el.getAttribute("data-agent");
      if (completed.has(agent)) {
        el.classList.add("done");
        el.querySelector("em").textContent = "COMPLETED";
      }
    });

    // KPIs
    const dmg = data.damage_assessment || {};
    const flood = data.flood_segmentation || {};
    const prio = data.priority_summary || {};
    const spatial = data.spatial_impact || {};

    document.getElementById("kpi-severity").textContent = dmg.severity_grade || "—";
    document.getElementById("kpi-flood").textContent = `${flood.flood_coverage_pct ?? 0}%`;
    document.getElementById("kpi-critical").textContent = String((prio.CRITICAL || 0) + (prio.HIGH || 0));
    document.getElementById("kpi-pop").textContent = String(spatial.population_exposure_est || 0);

    document.getElementById("geo-accuracy-tag").textContent =
      `Accuracy: ±${data.geo_frame?.horizontal_accuracy_m ?? "—"}m (${data.geo_frame?.crs || "EPSG:4326"})`;

    document.getElementById("road-status").textContent = spatial.road_corridor_status || "—";
    const shelter = spatial.nearest_shelter || {};
    document.getElementById("nearest-shelter").textContent = shelter.name
      ? `${shelter.name} (${shelter.distance_to_hazard_m}m)`
      : "—";

    drawDamageChart(dmg.grade_breakdown || {});

    // Response Table
    const tbody = document.getElementById("response-tbody");
    const plan = data.response_plan || [];
    if (!plan.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="empty-cell">No actions generated.</td></tr>';
    } else {
      tbody.innerHTML = plan
        .map(
          (row) => `
          <tr>
            <td>#${row.rank}</td>
            <td><strong>${row.zone_or_asset_id}</strong></td>
            <td><span class="tier-pill tier-${row.priority_tier}">${row.priority_tier}</span></td>
            <td>${row.risk_score}</td>
            <td class="mono-tag">${Number(row.lat).toFixed(5)}, ${Number(row.lon).toFixed(5)}</td>
            <td>${row.recommended_action}</td>
          </tr>`
        )
        .join("");
    }

    // Facilities List
    const facList = document.getElementById("facilities-list");
    const facilities = spatial.nearby_facilities || [];
    facList.innerHTML = facilities.length
      ? facilities
          .map(
            (f) =>
              `<li><strong>${f.name}</strong> (${f.type}) — ${f.distance_to_hazard_m}m ${
                f.at_risk ? '<span class="tier-pill tier-HIGH">AT RISK</span>' : ""
              }</li>`
          )
          .join("")
      : '<li class="muted">No facilities detected.</li>';

    // Map Layers
    if (map && data.geo_frame) {
      map.setView([data.geo_frame.center_lat, data.geo_frame.center_lon], 16);
      fetch(`/api/v1/assessments/${data.assessment_id}/map-layers`)
        .then((r) => r.json())
        .then((fc) => {
          if (geoLayer) map.removeLayer(geoLayer);
          geoLayer = L.geoJSON(fc, {
            style: (feature) => ({
              color: tierColor(feature.properties?.priority_tier),
              weight: 2,
              fillOpacity: 0.35,
            }),
            onEachFeature: (feature, layer) => {
              const p = feature.properties || {};
              layer.bindPopup(
                `<strong>${p.asset_id || p.name}</strong><br/>Tier: ${p.priority_tier || p.facility_type}<br/>${p.recommended_action || ""}`
              );
            },
          }).addTo(map);
        });
    }

    refreshHistory();
  }

  async function refreshHistory() {
    try {
      const res = await fetch("/api/v1/assessments");
      const json = await res.json();
      const list = document.getElementById("history-list");
      const items = json.assessments || [];
      if (!items.length) {
        list.innerHTML = '<li class="muted">No prior assessments recorded.</li>';
        return;
      }
      list.innerHTML = items
        .slice(0, 6)
        .map(
          (a) =>
            `<li><a href="#" data-load-id="${a.assessment_id}">${a.assessment_id}</a> — ${a.severity_grade} (Flood ${a.flood_coverage_pct}%)</li>`
        )
        .join("");

      list.querySelectorAll("[data-load-id]").forEach((link) => {
        link.addEventListener("click", async (e) => {
          e.preventDefault();
          const id = link.getAttribute("data-load-id");
          const r = await fetch(`/api/v1/assessments/${id}`);
          if (r.ok) renderAssessment(await r.json());
        });
      });
    } catch (_) {}
  }

  async function generateSyntheticDemoBlob() {
    const c = document.createElement("canvas");
    c.width = 512;
    c.height = 512;
    const ctx = c.getContext("2d");
    // Muddy floodwater background
    ctx.fillStyle = "#8a6d3b";
    ctx.fillRect(0, 0, 512, 512);
    // Simulated building footprints
    ctx.fillStyle = "#d1d5db";
    ctx.fillRect(70, 80, 120, 90);
    ctx.fillRect(280, 140, 140, 110);
    ctx.fillStyle = "#9ca3af";
    ctx.fillRect(140, 310, 160, 100);
    return new Promise((resolve) => c.toBlob(resolve, "image/png"));
  }

  document.addEventListener("DOMContentLoaded", () => {
    initMap();
    refreshHistory();

    const form = document.getElementById("assessment-form");
    const feedback = document.getElementById("form-feedback");

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      feedback.textContent = "Running multi-agent assessment...";
      const fd = new FormData(form);
      try {
        const res = await fetch("/api/v1/assessments", { method: "POST", body: fd });
        const body = await res.json();
        if (!res.ok) {
          feedback.textContent = `Error: ${body.detail || "Assessment failed"}`;
          return;
        }
        feedback.textContent = `Completed ${body.assessment_id}`;
        renderAssessment(body);
      } catch (err) {
        feedback.textContent = `Network error: ${err.message}`;
      }
    });

    document.getElementById("demo-btn").addEventListener("click", async () => {
      feedback.textContent = "Generating synthetic flood-zone aerial image & running pipeline...";
      const blob = await generateSyntheticDemoBlob();
      const fd = new FormData();
      fd.append("post_image", blob, "synthetic_flood_sector.png");
      fd.append("center_lat", document.getElementById("center_lat").value || "13.0827");
      fd.append("center_lon", document.getElementById("center_lon").value || "80.2707");
      fd.append("gsd_meters", document.getElementById("gsd_meters").value || "0.5");

      const res = await fetch("/api/v1/assessments", { method: "POST", body: fd });
      const body = await res.json();
      if (res.ok) {
        feedback.textContent = `Synthetic demo completed: ${body.assessment_id}`;
        renderAssessment(body);
      } else {
        feedback.textContent = `Demo failed: ${body.detail}`;
      }
    });

    document.getElementById("export-csv-btn").addEventListener("click", () => {
      if (currentAssessmentId) {
        window.location.href = `/api/v1/assessments/${currentAssessmentId}/export/csv`;
      }
    });

    document.getElementById("export-geojson-btn").addEventListener("click", () => {
      if (currentAssessmentId) {
        window.location.href = `/api/v1/assessments/${currentAssessmentId}/export/geojson`;
      }
    });
  });
})();
