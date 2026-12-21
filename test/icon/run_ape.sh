#!/bin/bash
# SPDX-FileCopyrightText: 2026 The ICON EBFM ComIn Plugin Authors
#
# SPDX-License-Identifier: BSD-3-Clause

# Runs a short ICON aquaplanet with AES physics (test case APE_aes), with or
# without the plugin. It needs no input data but a global R02B04 grid
# (${ICON_APE_GRID}): the initial state, the SST and the ozone are analytic or
# off, and ICON computes its interpolation coefficients itself.
#
#   test/icon/run_ape.sh --plugin yes     # with the plugin, the check plugin
#                                         # and EBFM's stand-in
#   test/icon/run_ape.sh --plugin no      # ICON alone, same configuration
#
# The environment script given with --env (default env/local.sh) is sourced
# first. The run directory is
# ${ICON_BUILD_DIR}/experiments/ebfm_comin_ape_<plugin>. Both runs initialise
# YAC (coupled_to_output), so that they differ by the plugin alone; their
# output is compared to check that the plugin leaves ICON unchanged.

set -eu

repo=$(cd "$(dirname "$0")/../.."; pwd)

env_script=${repo}/env/local.sh
plugin=yes
hours=3
icon_ranks=4
while test $# -gt 0; do
  case $1 in
    --env) env_script=$2; shift 2 ;;
    --plugin) plugin=$2; shift 2 ;;
    --hours) hours=$2; shift 2 ;;
    --ranks) icon_ranks=$2; shift 2 ;;
    *) echo "unknown argument $1" >&2; exit 1 ;;
  esac
done

# shellcheck disable=SC1090
source "${env_script}"

: "${EBFM_COMIN_PREFIX:?the environment script sets no EBFM_COMIN_PREFIX}"
: "${ICON_APE_GRID:?set ICON_APE_GRID to a global R02B04 ICON grid file}"
rundir=${ICON_BUILD_DIR}/experiments/ebfm_comin_ape_${plugin}
start_date=2020-01-01T00:00:00Z
end_date=$(date -u -d "2020-01-01 00:00:00 UTC + ${hours} hours" +%Y-%m-%dT%H:%M:%SZ)
grid=$(basename "${ICON_APE_GRID}")

rm -rf "${rundir}"
mkdir -p "${rundir}" && cd "${rundir}"

ln -s "${ICON_APE_GRID}" "${grid}"
ln -s "${ICON_BUILD_DIR}/data/rrtmgp-gas-lw-g128.nc" coefficients_lw.nc
ln -s "${ICON_BUILD_DIR}/data/rrtmgp-gas-sw-g112.nc" coefficients_sw.nc
ln -s "${ICON_BUILD_DIR}/data/ECHAM6_CldOptProps_rrtmgp_lw.nc" rrtmgp-cloud-optics-coeffs-lw.nc
ln -s "${ICON_BUILD_DIR}/data/ECHAM6_CldOptProps_rrtmgp_sw.nc" rrtmgp-cloud-optics-coeffs-sw.nc

cat > icon_master.namelist << EOF
&master_nml
 lrestart = .false.
/
&master_time_control_nml
 calendar             = 'proleptic gregorian'
 experimentStartDate  = '${start_date}'
 experimentStopDate   = '${end_date}'
 restartTimeIntval    = 'P1Y'
 checkpointTimeIntval = 'P1Y'
/
&time_nml
 is_relative_time = .false.
/
&master_model_nml
 model_name              = "atmo"
 model_namelist_filename = "NAMELIST_atm"
 model_type              = 1
 model_min_rank          = 0
 model_max_rank          = $((icon_ranks - 1))
 model_inc_rank          = 1
/
EOF

cat > NAMELIST_atm << EOF
&coupling_mode_nml
 coupled_to_output = .true.
/
&parallel_nml
 nproma       = 32
 num_io_procs = 0
/
&grid_nml
 dynamics_grid_filename = '${grid}'
/
&run_nml
 num_lev       = 90
 modelTimeStep = 'PT4M'
 ltestcase     = .true.
 ldynamics     = .true.
 ltransport    = .true.
 iforcing      = 2
 output        = 'nml'
 msg_level     = 10
/
&nh_testcase_nml
 nh_test_name = 'APE_aes'
 ape_sst_case = 'sst_qobs'
 zp_ape       = 101325
 ztmc_ape     = 25.006
/
&nonhydrostatic_nml
 ndyn_substeps       = 5
 damp_height         = 40000.
 rayleigh_coeff      = 1.2
 vwind_offctr        = 0.2
 divdamp_fac         = 0.004
 divdamp_order       = 24
 divdamp_trans_end   = 17500
 divdamp_trans_start = 12500
 divdamp_type        = 32
 exner_expol         = 0.333
 hbot_qvsubstep      = 16000.
 htop_moist_proc     = 22500.
 iadv_rhotheta       = 2
 igradp_method       = 3
 itime_scheme        = 4
 ivctype             = 2
 l_zdiffu_t          = .true.
 thhgtd_zdiffu       = 125.
 thslp_zdiffu        = 0.02
/
&interpol_nml
 lrbf_read = .false.
/
&sleve_nml
 min_lay_thckn   = 25.
 max_lay_thckn   = 400.
 top_height      = 75000.
 stretch_fac     = 0.9
 decay_scale_1   = 4000.
 decay_scale_2   = 2500.
 decay_exp       = 1.2
 flat_height     = 22500.
 htop_thcknlimit = 14000.
/
&initicon_nml
 lread_ana = .false.
/
&diffusion_nml
/
&transport_nml
 ihadv_tracer = 20, 20, 20, 20, 20, 20
 itype_hlimit = 3, 4, 4, 4, 4, 4
 ivadv_tracer = 3, 3, 3, 3, 3, 3
 tracer_names = 'hus', 'clw', 'cli', 'qr', 'qs', 'qg'
/
&aes_phy_nml
 aes_phy_config(1)%dt_rad = 'PT8M'
 aes_phy_config(1)%dt_vdf = 'PT4M'
 aes_phy_config(1)%dt_mig = 'PT4M'
 aes_phy_config(1)%ljsb   = .false.
 aes_phy_config(1)%lamip  = .false.
 aes_phy_config(1)%lice   = .false.
 aes_phy_config(1)%lmlo   = .false.
 aes_phy_config(1)%llake  = .false.
/
&aes_rad_nml
 aes_rad_config(1)%isolrad     = 2
 aes_rad_config(1)%l_orbvsop87 = .false.
 aes_rad_config(1)%cecc        = 0.0
 aes_rad_config(1)%cobld       = 0.0
 aes_rad_config(1)%irad_h2o    = 1
 aes_rad_config(1)%irad_co2    = 2
 aes_rad_config(1)%irad_ch4    = 0
 aes_rad_config(1)%irad_n2o    = 0
 aes_rad_config(1)%irad_o3     = 0
 aes_rad_config(1)%irad_o2     = 0
 aes_rad_config(1)%irad_cfc11  = 0
 aes_rad_config(1)%irad_cfc12  = 0
 aes_rad_config(1)%irad_aero   = 0
/
&aes_vdf_nml
 aes_vdf_config(1)%pr0                = 0.7
 aes_vdf_config(1)%turb               = 2
 aes_vdf_config(1)%use_tmx            = .true.
 aes_vdf_config(1)%energy_type        = 2
 aes_vdf_config(1)%dissipation_factor = 1.3
 aes_vdf_config(1)%min_sfc_wind       = 4.
/
&cloud_mig_nml
/
&aes_cop_nml
 aes_cop_config(1)%cinhomi     = 0.6
 aes_cop_config(1)%cinhoml_cfl = 0.5
 aes_cop_config(1)%cinhoml_cfo = 0.5
 aes_cop_config(1)%cn1lnd      = 50.0
 aes_cop_config(1)%cn1sea      = 50.0
 aes_cop_config(1)%cn2lnd      = 220.0
 aes_cop_config(1)%cn2sea      = 100.0
/
&output_nml
 output_filename = 'ape_2d'
 filename_format = '<output_filename>_<datetime2>'
 filetype        = 5
 mode            = 1
 output_start    = '${start_date}'
 output_end      = '${end_date}'
 output_interval = 'PT1H'
 file_interval   = 'P1D'
 output_grid     = .true.
 ml_varlist      = 'tas', 'prlr', 'prls', 'sfcwind', 'rsds', 'rlds', 'clt',
                   'pres_sfc', 'huss', 'ts', 'hfls', 'hfss'
/
&output_nml
 output_filename = 'ape_3d'
 filename_format = '<output_filename>_<datetime2>'
 filetype        = 5
 mode            = 1
 output_start    = '${start_date}'
 output_end      = '${end_date}'
 output_interval = 'PT1H'
 file_interval   = 'P1D'
 ml_varlist      = 'ta', 'ua', 'va', 'hus', 'pfull'
/
EOF

launch=("${MPI_LAUNCH}" -n "${icon_ranks}" "${ICON_BUILD_DIR}/bin/icon")

if test "${plugin}" = yes; then
  cat >> NAMELIST_atm << EOF
&comin_plugin_nml
 name           = 'check_icon'
 plugin_library = '${EBFM_COMIN_PREFIX}/lib/libpython_adapter.so'
 options        = '${repo}/test/icon/check_icon.py ${repo}/python'
/
&comin_plugin_nml
 name           = 'ebfm_comin'
 plugin_library = '${EBFM_COMIN_PREFIX}/lib/libpython_adapter.so'
 options        = '${repo}/python/ebfm_comin_plugin.py'
/
EOF
  cat > coupling.yaml << EOF
timestep_unit: ISO_format
calendar: proleptic-gregorian
coupling:
  - source: {component: ebfm_comin, grid: icon_atmos_grid}
    target: {component: ebfm, grid: ebfm_grid}
    coupling_period: PT1H
    time_reduction: average
    src_lag: 1
    tgt_lag: 1
    interpolation:
      - nnn: {n: 1}
    field: [tas, pr_snow, pr, sfcwind, rsds, rlds, clt, sfcpres, huss]
EOF
  launch+=(: -n 1 python "${repo}/test/replay/ebfm_standin.py" coupling.yaml
           --values any --timestep PT1H --expect "${hours}")
else
  cat > coupling.yaml << EOF
timestep_unit: ISO_format
calendar: proleptic-gregorian
EOF
fi

export OMP_NUM_THREADS=1
echo "running in ${rundir}"
"${launch[@]}" > run.log 2>&1
echo "finished, log in ${rundir}/run.log"
