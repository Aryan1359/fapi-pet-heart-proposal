"""
ENGIN 222 - Integrated Final Assessment (Aryan Yaghobi)
SNR / CNR estimate for quantitative [68Ga]Ga-FAPI-46 cardiac PET after myocardial infarction.

This script reproduces every number in the Part 4 quantitative section (and the model numbers
quoted in Parts 2 and 3 and in the final report).

Each input has a tag:
    M = measured value taken from a published paper (short reference key in the note)
    A = my own assumption for this design
    S = scenario, a range I explore because no measured value exists
Nothing here is an experimental result. All outputs are model estimates.

Run:     python snr_cnr_model.py          (Python 3, standard library only)
Output:  model_results.json, model_results.md, calculation_inputs_and_sources.md (same folder)
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
N_A = 6.02214076e23  # Avogadro's number (1/mol)

# ------------------------------------------------------------------------------------------
# 1. Inputs: name -> (value, unit, tag, source or reason)
# ------------------------------------------------------------------------------------------
INPUTS = {
    # tracer, dose and protocol
    "A0_MBq": (150.0, "MBq", "A", "Injected activity, inside the 100-200 MBq used in a cardiac FAPI-46 study [jacc2025]"),
    "T_half_min": (67.71, "min", "M", "68Ga half-life (nuclear data)"),
    "positron_fraction": (0.889, "-", "M", "68Ga positron branching ratio (nuclear data)"),
    "t_uptake_min": (60.0, "min", "A", "Scan starts 60 min after injection, as in the FAPI-46 test-retest study [henrar2026]"),
    "T_scan_min": (20.0, "min", "A", "20-min list-mode acquisition over the heart"),
    "BW_kg": (80.0, "kg", "A", "Typical body weight of a post-MI patient"),
    "mass_nmol": (20.0, "nmol", "M", "FAPI-46 ligand mass per injection [loktev2019; meyer2020]"),
    "dose_coeff_mSv_per_MBq": (7.8e-3, "mSv/MBq", "M", "Effective dose coefficient of 68Ga-FAPI-46 [meyer2020]"),
    "ct_dose_mSv": (2.0, "mSv", "A", "Low-dose attenuation CT of the chest (a whole-body low-dose CT is higher)"),

    # uptake values (SUV = tissue activity / (injected activity / body weight), decay corrected)
    "SUV_blood": (1.4, "g/mL", "M", "Blood-pool SUVmean at 60 min, median 1.4 (IQR 1.2-1.5) [henrar2026]"),
    "TBR_remote": (1.0, "-", "M", "Remote myocardium TBRmax after MI [jacc2025]"),
    "TBRmax_infarct_wk1": (4.0, "-", "M", "Infarct TBRmax at week 1 [jacc2025]"),
    "TBRmax_periinfarct": (3.3, "-", "M", "Peri-infarct (border zone) TBRmax [jacc2025]"),
    "TBRmax_wk12": (2.7, "-", "M", "Infarct TBRmax at week 12 [jacc2025]"),
    "TBRmax_chronic": (1.7, "-", "M", "Chronic infarct TBRmax [jacc2025]"),
    "mean_to_max_ratio": (0.65, "-", "A", "SUVmean/SUVmax in a FAPI-positive zone: 5.3/8.9 = 0.60 (cohort means, 10 min p.i. [kessler2021]); 3.9/6.3 = 0.62 (one case [ijc2024])"),

    # noise reference: a published cardiac PET study (FDG, analog PET/CT)
    "CV_ref_nongated": (0.273, "-", "M", "Myocardial CV (spatial SD/mean in the VOI, includes tissue heterogeneity), non-gated [schultz2022]"),
    "CV_ref_moco": (0.321, "-", "M", "Myocardial CV, end-diastolic gate with respiratory motion correction [schultz2022]"),
    "ref_A0_MBq": (305.0, "MBq", "M", "Injected FDG activity in the reference study [schultz2022]"),
    "ref_uptake_min": (90.0, "min", "M", "FDG uptake time in the reference study [schultz2022]"),
    "ref_T_scan_min": (24.0, "min", "M", "List-mode duration in the reference study [schultz2022]"),
    "ref_T_half_min": (109.77, "min", "M", "18F half-life (nuclear data)"),
    "ref_positron_fraction": (0.967, "-", "M", "18F positron branching ratio (nuclear data)"),
    "ref_SUV_myocardium": (2.1, "g/mL", "M", "Myocardial FDG SUVmean in the reference study, about 2.1 [schultz2022]"),
    "rel_sensitivity": (1.7, "-", "A", "Digital TOF scanner vs the analog scanner of the reference study [vansluis2019]"),

    # resolution and partial volume
    "FWHM_scanner_mm": (3.6, "mm", "M", "Scanner transverse FWHM [vansluis2019]"),
    "FWHM_positron_mm": (2.5, "mm", "A", "Extra blur from the 68Ga positron range (rough FWHM equivalent)"),
    "FWHM_filter_mm": (4.0, "mm", "A", "Gaussian post-filter of the reconstruction"),
    "wall_thickness_mm": ([4.0, 5.0, 6.0, 8.0, 10.0], "mm", "S", "LV wall: 8-10 mm normal, 4-6 mm thinned infarct"),
    "SUV_lung": (0.3, "g/mL", "A", "Lung / fat next to the epicardium"),

    # regions and detectability
    "V_roi_mL": (5.0, "mL", "A", "About one AHA segment"),
    "k_corr": (2.0, "-", "A", "Neighbouring voxels are correlated; independent samples divided by this factor"),
    "CNR_low": (3.0, "-", "A", "Lower detectability limit I also report (Rose gives about 5)"),
    "CNR_high": (5.0, "-", "M", "Rose criterion, about 5 [rose1948]"),
    "noise_factors": ([1.0, 1.25, 1.5, 2.0], "-", "S", "Multipliers on the transferred noise (uncertainty of the noise transfer)"),

    # count-statistics cross-check (Budinger)
    "sens_kcps_per_MBq": (16.4, "kcps/MBq", "M", "NEMA sensitivity [vansluis2019]"),
    "atten_factor": (0.15, "-", "A", "Fraction of coincidences surviving attenuation in the chest (0.10-0.25 explored)"),
    "slice_area_cm2": (700.0, "cm2", "A", "Area of one thorax slice"),
    "SUV_body_mean": (1.0, "g/mL", "A", "Average SUV in the thorax slice"),
    "slice_mm": (4.0, "mm", "A", "Slice thickness for the 2D noise formula"),

    # from ligand concentration to target sites (order-of-magnitude scenario)
    "IC50_nM": (6.5, "nM", "M", "IC50 of FAPI-04 for human FAP, unchanged in FAPI-46 [lindner2018; loktev2019]; not a measured Kd"),
    "occupancy_low": (0.05, "-", "A", "Equilibrium occupancy F/(Kd+F) with F about 0.35 nM and Kd taken as 6.5 nM"),
    "occupancy_high": (0.50, "-", "A", "Upper bound, as if tracer were retained after binding (not supported by kinetic data)"),
    "cells_per_mL": ([1e7, 3e7, 1e8], "cells/mL", "S", "Activated fibroblast density in the border zone (not measured)"),
    "FAP_per_cell": ([1e4, 3e4, 1e5], "copies/cell", "S", "FAP copies per activated fibroblast (not measured)"),
    "membrane_um2": (2000.0, "um2", "A", "Membrane area of one elongated fibroblast"),

    # repeatability and sample size
    "RC_TBRpeak": (0.208, "-", "M", "Repeatability coefficient of TBRpeak, tumours [henrar2026]"),
    "RC_volume": (0.386, "-", "M", "Repeatability coefficient of lesion volume, tumours [henrar2026]"),
    "bio_sd_pct": (15.0, "%", "A", "Between-patient SD of the natural change between the two scans"),
    "effect_sizes": ([0.15, 0.25, 0.35], "-", "S", "Extra relative reduction caused by treatment"),
}


def val(name):
    return INPUTS[name][0]


# ------------------------------------------------------------------------------------------
# 2. Helper functions
# ------------------------------------------------------------------------------------------
def decay(t_min, half_life_min):
    """Fraction of activity left after t minutes."""
    return 2.0 ** (-t_min / half_life_min)


def mean_decay(T_min, half_life_min):
    """Average decay factor during an acquisition of length T (relative to the start)."""
    lam = math.log(2) / half_life_min
    return (1.0 - math.exp(-lam * T_min)) / (lam * T_min)


def slab_recovery(w_mm, fwhm_mm):
    """Recovery coefficient at the centre of a uniform slab of thickness w blurred by a Gaussian."""
    sigma = fwhm_mm / 2.3548
    return math.erf(w_mm / (2.0 * math.sqrt(2.0) * sigma))


def gauss_tail(z):
    """Fraction of a normal distribution above z standard deviations."""
    return 0.5 * (1.0 - math.erf(z / math.sqrt(2.0)))


def region_cnr(suv_zone, suv_remote, sigma_voxel, n_eff):
    """CNR of the difference of two regional means (zone minus remote).
    The regional SD is sigma_voxel / sqrt(n_eff); the zone SD grows with the square root of its mean.
    The covariance of the two means is neglected."""
    s_R = sigma_voxel / math.sqrt(n_eff)
    s_T = s_R * math.sqrt(suv_zone / suv_remote)
    return (suv_zone - suv_remote) / math.sqrt(s_T ** 2 + s_R ** 2), s_T, s_R


def min_region_contrast(cnr_target, suv_remote, sigma_voxel, n_eff):
    """Smallest contrast (SUV) that reaches cnr_target with region_cnr(). Solved by bisection."""
    lo, hi = 0.0, 20.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if region_cnr(suv_remote + mid, suv_remote, sigma_voxel, n_eff)[0] < cnr_target:
            lo = mid
        else:
            hi = mid
    return hi


def n_per_group(sd_pct, delta_pct, z_alpha=1.95996, z_beta=0.84162):
    """Two-group sample size, normal approximation (alpha 0.05 two-sided, power 0.80)."""
    return 2.0 * (z_alpha + z_beta) ** 2 * (sd_pct / delta_pct) ** 2


# ------------------------------------------------------------------------------------------
# 3. Calculations
# ------------------------------------------------------------------------------------------
R = {}

# 3a. activity at scan time and the meaning of one SUV unit
A0 = val("A0_MBq")
df = decay(val("t_uptake_min"), val("T_half_min"))
R["decay_factor_at_scan"] = df
R["activity_at_scan_MBq"] = A0 * df                                    # decay only, no biological clearance
R["kBq_per_mL_per_SUV_at_scan"] = A0 * 1000.0 / (val("BW_kg") * 1000.0) * df  # kBq/g, tissue density 1 g/mL
# ligand: 20 nmol spread over 80,000 mL -> 2.5e-4 nmol/mL = 0.25 nM for one SUV unit (mass does not decay)
R["nM_per_SUV"] = val("mass_nmol") / (val("BW_kg") * 1000.0) * 1000.0
R["mass_nmol_per_kg"] = val("mass_nmol") / val("BW_kg")

# 3b. uptake scenarios: SUVmean in a zone = TBRmax x blood SUV x mean/max ratio
SUVb = val("SUV_blood")
r = val("mean_to_max_ratio")
scen = {
    "A_infarct_week1": val("TBRmax_infarct_wk1") * SUVb * r,
    "B_periinfarct": val("TBRmax_periinfarct") * SUVb * r,
    "C_infarct_week12": val("TBRmax_wk12") * SUVb * r,
    "D_chronic_infarct": val("TBRmax_chronic") * SUVb * r,
}
# remote myocardium: no mean/max reduction applied (conservative, it gives the smaller contrast)
SUV_remote = val("TBR_remote") * SUVb
R["SUV_remote"] = SUV_remote
R["SUV_scenarios"] = scen

# 3c. voxel noise: scale the published CV by the ratio of detected counts
this_counts = (R["activity_at_scan_MBq"] * mean_decay(val("T_scan_min"), val("T_half_min"))
               * val("T_scan_min") * val("positron_fraction") * val("rel_sensitivity"))
ref_counts = (val("ref_A0_MBq") * decay(val("ref_uptake_min"), val("ref_T_half_min"))
              * mean_decay(val("ref_T_scan_min"), val("ref_T_half_min"))
              * val("ref_T_scan_min") * val("ref_positron_fraction"))
counts_ratio = this_counts / ref_counts
cv_scale = 1.0 / math.sqrt(counts_ratio)
R["counts_ratio_vs_reference"] = counts_ratio
R["CV_voxel_this_protocol"] = {"nongated": val("CV_ref_nongated") * cv_scale,
                               "gated_ED_motioncorrected": val("CV_ref_moco") * cv_scale}
sigma_voxel = {m: cv * SUV_remote for m, cv in R["CV_voxel_this_protocol"].items()}
R["sigma_voxel_SUV_units"] = sigma_voxel
# if noise followed local counts instead, remote FAPI myocardium (SUV 1.4) is colder than FDG myocardium (SUV 2.1)
R["local_count_noise_factor"] = math.sqrt(val("ref_SUV_myocardium") / SUV_remote)

# 3d. effective resolution and independent samples in a region
FWHM_eff = math.sqrt(val("FWHM_scanner_mm") ** 2 + val("FWHM_positron_mm") ** 2 + val("FWHM_filter_mm") ** 2)
n_res = val("V_roi_mL") * 1000.0 / FWHM_eff ** 3
n_eff = n_res / val("k_corr")
R["FWHM_effective_mm"] = FWHM_eff
R["resolution_elements_in_ROI"] = n_res
R["effective_independent_samples_in_ROI"] = n_eff

# 3e. CNR and SNR for every scenario
R["CNR_SNR"] = {}
for mode, sig in sigma_voxel.items():
    R["CNR_SNR"][mode] = {}
    for name, s in scen.items():
        c_roi, s_T, s_R = region_cnr(s, SUV_remote, sig, n_eff)
        R["CNR_SNR"][mode][name] = {
            "SUVmean_region": s,
            "contrast_SUV": s - SUV_remote,
            "CNR_voxel": (s - SUV_remote) / sig,      # contrast / remote voxel SD
            "SNR_voxel": s / sig,
            "CNR_ROI": c_roi,                         # contrast / SD of the difference of two regional means
            "SNR_ROI": s / s_T,
            "sigma_T_roi": s_T, "sigma_R_roi": s_R,
        }

# 3f. noise sensitivity: how the non-gated CNRs change if the transferred noise is too optimistic
R["noise_sensitivity"] = {}
for fac in val("noise_factors"):
    sig = sigma_voxel["nongated"] * fac
    R["noise_sensitivity"][f"x{fac:g}"] = {
        name: {"CNR_voxel": (s - SUV_remote) / sig, "CNR_ROI": region_cnr(s, SUV_remote, sig, n_eff)[0]}
        for name, s in scen.items()}

# 3g. how many remote voxels pass the FAPI-positive threshold by chance (TBR > 1.5 x blood SUVmean)
thr_SUV = 1.5 * SUVb
R["threshold_check"] = {}
for mode, sig in sigma_voxel.items():
    z = (thr_SUV - SUV_remote) / sig
    R["threshold_check"][mode] = {"threshold_SUV": thr_SUV, "z_vs_remote_voxel": z,
                                  "gaussian_tail_fraction_background_voxels": gauss_tail(z)}

# 3h. smallest detectable contrast
R["min_detectable_contrast_SUV"] = {
    mode: {"voxel_CNR5": val("CNR_high") * sig,
           "voxel_CNR3": val("CNR_low") * sig,
           "ROI_CNR5": min_region_contrast(val("CNR_high"), SUV_remote, sig, n_eff),
           "ROI_CNR3": min_region_contrast(val("CNR_low"), SUV_remote, sig, n_eff)}
    for mode, sig in sigma_voxel.items()}

# 3i. partial volume in a thin wall (idealised static slab)
R["partial_volume"] = {}
for w in val("wall_thickness_mm"):
    rc = slab_recovery(w, FWHM_eff)
    spill = (1.0 - rc) * 0.5 * (SUVb + val("SUV_lung"))  # spill-in, half from blood and half from lung
    R["partial_volume"][f"{w:.1f}"] = {
        "recovery_coefficient": rc,
        "measured_SUV_scenario_A": rc * scen["A_infarct_week1"] + spill,
        "measured_remote": rc * SUV_remote + spill,
        "apparent_contrast_A": rc * (scen["A_infarct_week1"] - SUV_remote)}

# 3j. count-statistics cross-check (Budinger 1977: %rms = 120 x cells^0.75 / sqrt(counts))
sens = val("sens_kcps_per_MBq") * 1e3 / 1e6                   # counts/s per Bq
md = mean_decay(val("T_scan_min"), val("T_half_min"))
slice_mL = val("slice_area_cm2") * val("slice_mm") / 10.0
slice_Bq = val("SUV_body_mean") * R["kBq_per_mL_per_SUV_at_scan"] * 1e3 * slice_mL
N_slice = slice_Bq * sens * val("atten_factor") * val("T_scan_min") * 60.0 * md
n_cells = val("slice_area_cm2") / (FWHM_eff / 10.0) ** 2
roi_Bq = scen["B_periinfarct"] * R["kBq_per_mL_per_SUV_at_scan"] * 1e3 * 2.0   # 2 mL border-zone region
N_roi = roi_Bq * sens * val("atten_factor") * val("T_scan_min") * 60.0 * md
R["counting_check"] = {
    "true_counts_per_4mm_slice": N_slice,
    "resolution_cells_per_slice": n_cells,
    "budinger_rms_noise_pct_per_cell": 120.0 * n_cells ** 0.75 / math.sqrt(N_slice),
    "budinger_rms_pct_atten_0.10": 120.0 * n_cells ** 0.75 / math.sqrt(N_slice * 0.10 / val("atten_factor")),
    "budinger_rms_pct_atten_0.25": 120.0 * n_cells ** 0.75 / math.sqrt(N_slice * 0.25 / val("atten_factor")),
    "true_counts_from_2mL_periinfarct_ROI": N_roi,
    "poisson_rel_sd_if_direct_counting_pct": 100.0 / math.sqrt(N_roi)}

# 3k. from the smallest detectable contrast to the number of FAP sites (order of magnitude only)
R["target_abundance"] = {"nM_per_SUV_unit": R["nM_per_SUV"], "needed": {}}
for mode in sigma_voxel:
    dSUV = R["min_detectable_contrast_SUV"][mode]["ROI_CNR5"]
    bound_nM = dSUV * R["nM_per_SUV"]
    molecules = bound_nM * 1e-12 * N_A          # 1 nM = 1e-12 mol/mL
    R["target_abundance"]["needed"][mode] = {
        "min_detectable_dSUV_ROI_CNR5": dSUV, "bound_ligand_nM": bound_nM,
        "bound_molecules_per_mL": molecules,
        "FAP_needed_per_mL_occupancy_high": molecules / val("occupancy_high"),
        "FAP_needed_per_mL_occupancy_low": molecules / val("occupancy_low")}
R["target_abundance"]["available_FAP_per_mL_scenarios"] = {
    f"{c:.0e} cells x {p:.0e} FAP": c * p for c in val("cells_per_mL") for p in val("FAP_per_cell")}
R["target_abundance"]["FAP_per_um2_membrane"] = {f"{p:.0e}": p / val("membrane_um2") for p in val("FAP_per_cell")}

# 3l. repeatability and sample size for a two-arm study (change between scan 1 and scan 2)
# RC = 2.77 x wCV; the change between two scans has measurement SD sqrt(2) x wCV
sd_meas_TBR = math.sqrt(2.0) * val("RC_TBRpeak") / 2.77 * 100.0
sd_meas_vol = math.sqrt(2.0) * val("RC_volume") / 2.77 * 100.0
sd_tot_TBR = math.sqrt(sd_meas_TBR ** 2 + val("bio_sd_pct") ** 2)
sd_tot_vol = math.sqrt(sd_meas_vol ** 2 + val("bio_sd_pct") ** 2)
R["repeatability_power"] = {
    "sd_percent_change_measurement_only_TBR": sd_meas_TBR,
    "sd_percent_change_measurement_only_volume": sd_meas_vol,
    "sd_total_TBR_pct": sd_tot_TBR, "sd_total_volume_pct": sd_tot_vol,
    "scenarios": {f"effect_{round(e * 100)}pct": {
        "n_per_group_TBRpeak": math.ceil(n_per_group(sd_tot_TBR, e * 100)),
        "n_per_group_FPV": math.ceil(n_per_group(sd_tot_vol, e * 100))} for e in val("effect_sizes")}}

# 3m. radiation dose per visit
tracer = A0 * val("dose_coeff_mSv_per_MBq")
R["radiation_dose"] = {"tracer_mSv_per_scan": tracer, "ct_mSv_per_scan": val("ct_dose_mSv"),
                       "total_mSv_per_scan": tracer + val("ct_dose_mSv")}

# 3n. how precise are the published detection rates? (exact Clopper-Pearson bound when all n agree)
# if x = n, the lower 95 % bound of the proportion is (0.025)^(1/n)
# the 78 positive scans in weeks 1-4 come from 40 patients, so the patient is used as the unit
R["published_detection_ci"] = {
    "sensitivity_40_of_40_patients_lower95": 0.025 ** (1.0 / 40),     # all 40 acute MI patients positive [jacc2025]
    "sensitivity_11_of_11_patients_lower95": 0.025 ** (1.0 / 11),     # all 11 patients positive [ijc2024]
    "specificity_19_of_19_volunteers_lower95": 0.025 ** (1.0 / 19),   # no uptake in 19 control volunteers [jacc2025]
    # n needed so that an all-correct result gives a lower 95 % bound of at least 99 %
    "n_needed_for_lower_bound_99pct": math.ceil(math.log(0.025) / math.log(0.99))}

# ------------------------------------------------------------------------------------------
# 4. Save and print
# ------------------------------------------------------------------------------------------
with open(os.path.join(HERE, "model_results.json"), "w", encoding="utf8") as fh:
    json.dump({"inputs": {k: {"value": v[0], "unit": v[1], "tag": v[2], "source": v[3]} for k, v in INPUTS.items()},
               "results": R}, fh, indent=1)

rows = ["# Calculation inputs and sources", "",
        "Tags: M = measured in a cited paper, A = my assumption, S = scenario range.", "",
        "| Input | Value | Unit | Tag | Source or reason |", "|---|---|---|---|---|"]
for k, (v, u, t, s) in INPUTS.items():
    vv = ", ".join(f"{x:g}" for x in v) if isinstance(v, list) else f"{v:g}"
    rows.append(f"| {k} | {vv} | {u} | {t} | {s} |")
with open(os.path.join(HERE, "calculation_inputs_and_sources.md"), "w", encoding="utf8") as fh:
    fh.write("\n".join(rows) + "\n")

ng = R["CNR_SNR"]["nongated"]
out = ["# Model results (generated by snr_cnr_model.py)", "",
       f"Activity at scan start (decay only): {R['activity_at_scan_MBq']:.1f} MBq; 1 SUV = {R['kBq_per_mL_per_SUV_at_scan']:.2f} kBq/mL "
       f"= {R['nM_per_SUV']:.3f} nM ligand.",
       f"Remote SUV {SUV_remote:.2f}; effective FWHM {FWHM_eff:.2f} mm; {n_eff:.1f} independent samples in {val('V_roi_mL'):g} mL.",
       f"Counts ratio vs reference study {counts_ratio:.3f} -> CV x{cv_scale:.3f}: non-gated "
       f"{R['CV_voxel_this_protocol']['nongated'] * 100:.1f} % (sigma {sigma_voxel['nongated']:.3f} SUV), gated + motion corrected "
       f"{R['CV_voxel_this_protocol']['gated_ED_motioncorrected'] * 100:.1f} % (sigma {sigma_voxel['gated_ED_motioncorrected']:.3f} SUV).",
       f"Local-count noise factor (FDG myocardium SUV 2.1 vs remote 1.4): x{R['local_count_noise_factor']:.2f}.", "",
       "## CNR and SNR", "", "| Mode | Scenario | SUVmean | Contrast | CNR voxel | CNR region | SNR voxel | SNR region |",
       "|---|---|---|---|---|---|---|---|"]
for mode, d in R["CNR_SNR"].items():
    for name, v in d.items():
        out.append(f"| {mode} | {name} | {v['SUVmean_region']:.2f} | {v['contrast_SUV']:.2f} | {v['CNR_voxel']:.1f} | "
                   f"{v['CNR_ROI']:.1f} | {v['SNR_voxel']:.1f} | {v['SNR_ROI']:.1f} |")
out += ["", "## Noise sensitivity (non-gated; CNR voxel / CNR region)", ""]
for fac, d in R["noise_sensitivity"].items():
    out.append(f"- noise {fac}: " + "; ".join(f"{n}: {v['CNR_voxel']:.1f} / {v['CNR_ROI']:.1f}" for n, v in d.items()))
t = R["threshold_check"]["nongated"]
out += ["", f"## Threshold check: TBR 1.5 = SUV {t['threshold_SUV']:.2f}, z = {t['z_vs_remote_voxel']:.2f}, "
        f"{t['gaussian_tail_fraction_background_voxels'] * 100:.1f} % of remote voxels above it (non-gated, before a cluster rule)", "",
        "## Smallest detectable contrast (SUV)"]
for mode, d in R["min_detectable_contrast_SUV"].items():
    out.append(f"- {mode}: voxel CNR 5 {d['voxel_CNR5']:.2f}, voxel CNR 3 {d['voxel_CNR3']:.2f}, "
               f"region CNR 5 {d['ROI_CNR5']:.2f}, region CNR 3 {d['ROI_CNR3']:.2f}")
out += ["", "## Partial volume (slab model)", "", "| Wall (mm) | RC | Apparent contrast, week 1 |", "|---|---|---|"]
for w, d in R["partial_volume"].items():
    out.append(f"| {w} | {d['recovery_coefficient']:.2f} | {d['apparent_contrast_A']:.2f} |")
cc = R["counting_check"]
out += ["", "## Count-statistics cross-check",
        f"- {cc['true_counts_per_4mm_slice']:.2e} true counts per 4 mm slice, {cc['resolution_cells_per_slice']:.0f} resolution cells, "
        f"Budinger noise {cc['budinger_rms_noise_pct_per_cell']:.0f} % (range {cc['budinger_rms_pct_atten_0.25']:.0f}-{cc['budinger_rms_pct_atten_0.10']:.0f} %)",
        f"- {cc['true_counts_from_2mL_periinfarct_ROI']:.2e} counts from a 2 mL border-zone region "
        f"(direct counting would give {cc['poisson_rel_sd_if_direct_counting_pct']:.1f} %)", "", "## Ligand to FAP sites"]
for mode, d in R["target_abundance"]["needed"].items():
    out.append(f"- {mode}: dSUV {d['min_detectable_dSUV_ROI_CNR5']:.2f} -> {d['bound_ligand_nM']:.3f} nM -> "
               f"{d['bound_molecules_per_mL']:.2e} molecules/mL -> FAP sites {d['FAP_needed_per_mL_occupancy_high']:.1e} "
               f"(occupancy 0.5) to {d['FAP_needed_per_mL_occupancy_low']:.1e} (occupancy 0.05) per mL")
pw = R["repeatability_power"]
out += ["", "## Sample size (per group, 80 % power)",
        f"- SD of % change: TBRpeak {pw['sd_total_TBR_pct']:.1f} (measurement {pw['sd_percent_change_measurement_only_TBR']:.1f}), "
        f"FPV {pw['sd_total_volume_pct']:.1f} (measurement {pw['sd_percent_change_measurement_only_volume']:.1f})"]
for k, d in pw["scenarios"].items():
    out.append(f"- {k}: TBRpeak {d['n_per_group_TBRpeak']}, FPV {d['n_per_group_FPV']}")
rd = R["radiation_dose"]
out += ["", f"## Dose: tracer {rd['tracer_mSv_per_scan']:.2f} mSv + CT {rd['ct_mSv_per_scan']:.1f} mSv = {rd['total_mSv_per_scan']:.2f} mSv per visit"]
ci = R["published_detection_ci"]
out += ["", "## Exact lower 95 % bounds of published detection rates",
        f"- 40/40 patients: {ci['sensitivity_40_of_40_patients_lower95'] * 100:.1f} %; 11/11 patients: "
        f"{ci['sensitivity_11_of_11_patients_lower95'] * 100:.1f} %; 0/19 volunteers positive (specificity): "
        f"{ci['specificity_19_of_19_volunteers_lower95'] * 100:.1f} %",
        f"- all-correct cases needed for a lower bound of 99 %: {ci['n_needed_for_lower_bound_99pct']}"]
with open(os.path.join(HERE, "model_results.md"), "w", encoding="utf8") as fh:
    fh.write("\n".join(out) + "\n")
print("\n".join(out))
