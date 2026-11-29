/*
 * JavaScript port of the CNR / SNR part of snr_cnr_model.py (sections 3a-3f).
 * Same inputs, same formulas. Pure functions, no page code, so it also runs in Node for the test.
 * Every output is a MODEL ESTIMATE, not a measurement.
 */
(function (root) {
  "use strict";

  // Fixed inputs, copied unchanged from INPUTS in snr_cnr_model.py
  var FIXED = {
    T_half_min: 67.71,            // 68Ga half-life (M)
    positron_fraction: 0.889,     // 68Ga (M)
    BW_kg: 80.0,                  // body weight (A)
    SUV_blood: 1.4,               // blood-pool SUVmean at 60 min (M, henrar2026)
    TBR_remote: 1.0,              // (M, jacc2025)
    TBRmax: { A_infarct_week1: 4.0, B_periinfarct: 3.3, C_infarct_week12: 2.7, D_chronic_infarct: 1.7 }, // (M, jacc2025)
    mean_to_max_ratio: 0.65,      // (A)
    CV_ref_nongated: 0.273,       // (M, schultz2022)
    CV_ref_moco: 0.321,           // (M, schultz2022)
    ref_A0_MBq: 305.0, ref_uptake_min: 90.0, ref_T_scan_min: 24.0, // reference FDG study (M)
    ref_T_half_min: 109.77, ref_positron_fraction: 0.967,          // 18F (M)
    rel_sensitivity: 1.7,         // digital TOF vs analog (A)
    FWHM_scanner_mm: 3.6, FWHM_positron_mm: 2.5, FWHM_filter_mm: 4.0,
    k_corr: 2.0                   // (A)
  };

  // The five inputs the page lets you change, with the script's defaults
  var DEFAULTS = { A0_MBq: 150.0, t_uptake_min: 60.0, T_scan_min: 20.0, noise_factor: 1.0, V_roi_mL: 5.0 };

  var SCENARIOS = [
    { key: "A_infarct_week1", label: "Infarct, week 1" },
    { key: "B_periinfarct", label: "Border zone" },
    { key: "C_infarct_week12", label: "Infarct, week 12" },
    { key: "D_chronic_infarct", label: "Chronic infarct" }
  ];

  function decay(t, hl) { return Math.pow(2, -t / hl); }
  function meanDecay(T, hl) { var lam = Math.LN2 / hl; return (1 - Math.exp(-lam * T)) / (lam * T); }

  // CNR of the difference of two regional means (zone minus remote); same as region_cnr() in Python
  function regionCnr(suvZone, suvRemote, sigmaVoxel, nEff) {
    var sR = sigmaVoxel / Math.sqrt(nEff);
    var sT = sR * Math.sqrt(suvZone / suvRemote);
    return { cnr: (suvZone - suvRemote) / Math.sqrt(sT * sT + sR * sR), sT: sT, sR: sR };
  }

  function compute(user) {
    var p = {};
    for (var k in DEFAULTS) p[k] = (user && user[k] != null) ? Number(user[k]) : DEFAULTS[k];
    var f = FIXED;

    // 3a. activity at scan start (decay only)
    var activityAtScan = p.A0_MBq * decay(p.t_uptake_min, f.T_half_min);

    // 3b. uptake scenarios: SUVmean = TBRmax x blood SUV x mean/max ratio
    var suvRemote = f.TBR_remote * f.SUV_blood;
    var suv = {};
    SCENARIOS.forEach(function (s) { suv[s.key] = f.TBRmax[s.key] * f.SUV_blood * f.mean_to_max_ratio; });

    // 3c. voxel noise: published CV scaled by the ratio of detected counts
    var thisCounts = activityAtScan * meanDecay(p.T_scan_min, f.T_half_min) * p.T_scan_min *
      f.positron_fraction * f.rel_sensitivity;
    var refCounts = f.ref_A0_MBq * decay(f.ref_uptake_min, f.ref_T_half_min) *
      meanDecay(f.ref_T_scan_min, f.ref_T_half_min) * f.ref_T_scan_min * f.ref_positron_fraction;
    var countsRatio = thisCounts / refCounts;
    var cvScale = 1 / Math.sqrt(countsRatio);
    var cv = { nongated: f.CV_ref_nongated * cvScale, gated_ED_motioncorrected: f.CV_ref_moco * cvScale };

    // 3f. noise multiplier (the script applies x1 to x2 to the non-gated noise; here to the selected image)
    var sigma = {};
    for (var m in cv) sigma[m] = cv[m] * suvRemote * p.noise_factor;

    // 3d. effective resolution and independent samples in the region
    var fwhm = Math.sqrt(Math.pow(f.FWHM_scanner_mm, 2) + Math.pow(f.FWHM_positron_mm, 2) + Math.pow(f.FWHM_filter_mm, 2));
    var nRes = p.V_roi_mL * 1000 / Math.pow(fwhm, 3);
    var nEff = nRes / f.k_corr;

    // 3e. CNR and SNR for every scenario
    var out = {};
    for (var mode in sigma) {
      out[mode] = {};
      SCENARIOS.forEach(function (s) {
        var z = suv[s.key], r = regionCnr(z, suvRemote, sigma[mode], nEff);
        out[mode][s.key] = {
          SUVmean_region: z, contrast_SUV: z - suvRemote,
          CNR_voxel: (z - suvRemote) / sigma[mode], SNR_voxel: z / sigma[mode],
          CNR_ROI: r.cnr, SNR_ROI: z / r.sT
        };
      });
    }
    return {
      params: p, activity_at_scan_MBq: activityAtScan, SUV_remote: suvRemote, counts_ratio: countsRatio,
      CV_voxel: cv, sigma_voxel: sigma, FWHM_effective_mm: fwhm, n_eff: nEff, CNR_SNR: out
    };
  }

  var api = { FIXED: FIXED, DEFAULTS: DEFAULTS, SCENARIOS: SCENARIOS, ROSE: 5, compute: compute };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.FapiModel = api;
})(this);
