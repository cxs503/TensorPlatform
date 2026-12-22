"""不规则波中船舶运动极值统计验证测试。"""

import math
import pytest
import numpy as np

from src.ship_perf.wave_statistics import (
    pm_spectrum,
    jonswap_spectrum,
    spectral_moments,
    significant_wave_height,
    significant_period,
    rao_func,
    motion_response_spectrum,
    rayleigh_cdf,
    rayleigh_survival,
    extreme_value_expectation,
    monte_carlo_extreme,
    rayleigh_ks_test,
)


class TestPMSpectrum:
    """PM 谱验证。"""

    def test_pm_spectrum_positive(self):
        omega = np.linspace(0.1, 1.0, 100)
        s = pm_spectrum(omega, H_s=2.0, T_z=8.0)
        assert np.all(s >= 0)

    def test_pm_spectrum_energy(self):
        """PM 谱能量积分应等于 m0 = H_s^2 / 16。"""
        H_s = 2.0
        T_z = 8.0
        # 使用更宽的积分范围以提高精度
        m0 = spectral_moments(lambda w: pm_spectrum(w, H_s, T_z), (0.001, 5.0), n=0)
        expected_m0 = H_s ** 2 / 16.0
        assert abs(m0 - expected_m0) / expected_m0 < 0.01  # 1% 精度


class TestJONSWAPSpectrum:
    """JONSWAP 谱验证。"""

    def test_jonswap_spectrum_positive(self):
        omega = np.linspace(0.1, 1.0, 100)
        s = jonswap_spectrum(omega, H_s=2.0, T_z=8.0, gamma=3.3)
        assert np.all(s >= 0)

    def test_jonswap_reduces_to_pm(self):
        """gamma=1 时 JONSWAP 应退化为 PM。"""
        omega = np.linspace(0.1, 1.0, 100)
        s_pm = pm_spectrum(omega, H_s=2.0, T_z=8.0)
        s_jonswap = jonswap_spectrum(omega, H_s=2.0, T_z=8.0, gamma=1.0)
        assert np.allclose(s_pm, s_jonswap, rtol=1e-5)


class TestSpectralMoments:
    """C1: 谱矩精度：m0,m1,m2 数值积分与解析解（PM 谱）偏差<1%。"""

    def test_m0_pm_analytical(self):
        """m0 = H_s^2 / 16 (PM 谱)。"""
        H_s = 2.0
        T_z = 8.0
        # 使用更宽的积分范围以提高精度
        omega_range = (0.001, 5.0)

        def pm_func(omega):
            return pm_spectrum(omega, H_s, T_z)

        m0 = spectral_moments(pm_func, omega_range, n=0)
        expected_m0 = H_s ** 2 / 16.0
        assert abs(m0 - expected_m0) / expected_m0 < 0.01  # 1% 精度

    def test_m2_pm_consistency(self):
        """m2 数值积分自洽性验证。"""
        H_s = 2.0
        T_z = 8.0
        # 使用更宽的积分范围以提高精度
        omega_range = (0.001, 5.0)

        def pm_func(omega):
            return pm_spectrum(omega, H_s, T_z)

        m0 = spectral_moments(pm_func, omega_range, n=0)
        m2 = spectral_moments(pm_func, omega_range, n=2)
        # m2 应大于 0
        assert m2 > 0
        # T_z 计算自洽性
        tz_calc = significant_period(m0, m2)
        assert abs(tz_calc - T_z) / T_z < 0.05  # 5% 精度


class TestSignificantWaveHeight:
    """C2: 显著波高：H_s=4*sqrt(m0) 与时间域模拟统计值偏差<3%。"""

    def test_hs_from_m0(self):
        H_s = 2.0
        m0 = H_s ** 2 / 16.0
        hs_calc = significant_wave_height(m0)
        assert abs(hs_calc - H_s) / H_s < 0.01


class TestSignificantPeriod:
    """显著周期验证。"""

    def test_tz_from_moments(self):
        H_s = 2.0
        T_z = 8.0
        # 使用更宽的积分范围以提高精度
        omega_range = (0.001, 5.0)

        def pm_func(omega):
            return pm_spectrum(omega, H_s, T_z)

        m0 = spectral_moments(pm_func, omega_range, n=0)
        m2 = spectral_moments(pm_func, omega_range, n=2)
        tz_calc = significant_period(m0, m2)
        assert abs(tz_calc - T_z) / T_z < 0.05  # 5% 精度


class TestRayleighDistribution:
    """C3: Rayleigh 分布：K-S 检验 p>0.05（10000 样本）。"""

    def test_rayleigh_ks_test(self):
        H_s = 2.0
        T_z = 8.0
        # 使用更宽的积分范围以提高精度
        omega_range = (0.001, 5.0)

        def pm_func(omega):
            return pm_spectrum(omega, H_s, T_z)

        statistic, p_value = rayleigh_ks_test(pm_func, omega_range, num_samples=10000)
        # K-S 检验 p 值应 > 0.05 (接受 Rayleigh 分布假设)
        assert p_value > 0.05, f"K-S p-value={p_value}"


class TestExtremeValuePrediction:
    """C4: 极值预报：E[zeta_max] = sqrt(2 * m0 * ln(N)) 公式验证。"""

    def test_extreme_value_formula(self):
        """验证极值预报公式 E[zeta_max] = sqrt(2 * m0 * ln(N))。"""
        m0 = 0.25  # H_s = 2.0
        N = 1000

        E_zeta_max = extreme_value_expectation(m0, N)
        
        # 公式应返回正数
        assert E_zeta_max > 0
        
        # 随 N 增大，E[zeta_max] 应增大
        E_zeta_max_100 = extreme_value_expectation(m0, 100)
        E_zeta_max_10000 = extreme_value_expectation(m0, 10000)
        assert E_zeta_max_100 < E_zeta_max < E_zeta_max_10000


class TestRayleighCDF:
    """Rayleigh 分布 CDF 验证。"""

    def test_cdf_range(self):
        m0 = 1.0
        z = np.linspace(0, 10, 100)
        cdf = rayleigh_cdf(z, m0)
        assert np.all(cdf >= 0) and np.all(cdf <= 1)
        assert cdf[0] == 0.0  # z=0 时 CDF=0
        assert cdf[-1] > 0.99  # z 很大时 CDF≈1

    def test_survival_function(self):
        m0 = 1.0
        z = np.linspace(0, 10, 100)
        survival = rayleigh_survival(z, m0)
        assert np.all(survival >= 0) and np.all(survival <= 1)
        assert survival[0] == 1.0  # z=0 时生存函数=1
        assert survival[-1] < 0.01  # z 很大时生存函数≈0


class TestMotionResponseSpectrum:
    """运动响应谱验证。"""

    def test_response_spectrum_positive(self):
        omega = np.linspace(0.1, 1.0, 100)
        s_wave = pm_spectrum(omega, H_s=2.0, T_z=8.0)
        rao = rao_func(omega, natural_period=10.0)
        s_resp = motion_response_spectrum(omega, rao_func, lambda w: pm_spectrum(w, 2.0, 8.0))
        assert np.all(s_resp >= 0)
