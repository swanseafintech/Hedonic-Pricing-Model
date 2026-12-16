"""Estimate the hedonic regression and test how well it predicts.

    ln(price) = a + b * ln(size) + c * new_build
                + floor band + build era + postcode sector + sale year + e

b          : size elasticity. A 10% larger flat sells for about b x 10% more.
dummies    : each is a log premium versus the reference category in data.BASE;
             exp(coef) - 1 is the % premium.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sklearn.model_selection import KFold
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor

from .data import REGRESSORS


@dataclass
class HedonicFit:
    params: pd.Series
    se_classic: pd.Series
    se_robust: pd.Series
    cov_robust: pd.DataFrame
    r2: float
    adj_r2: float
    sigma: float
    n: int
    df_resid: int
    smear: float  # Duan (1983) retransformation factor
    diagnostics: dict = field(default_factory=dict)

    def coefficient_table(self) -> pd.DataFrame:
        t = self.params / self.se_robust
        return pd.DataFrame({"coef": self.params, "premium_pct": np.exp(self.params) - 1,
                             "se_classic": self.se_classic, "se_robust_hc1": self.se_robust,
                             "t_robust": t, "p_robust": 2 * stats.t.sf(np.abs(t), self.df_resid)})


def design(df: pd.DataFrame) -> pd.DataFrame:
    return sm.add_constant(df[REGRESSORS].astype(float), has_constant="add")


def fit(df: pd.DataFrame, diagnostics: bool = True) -> HedonicFit:
    X, y = design(df), df["ln_price"]
    ols = sm.OLS(y, X).fit()
    rob = ols.get_robustcov_results(cov_type="HC1")
    diag = {}
    if diagnostics:
        diag = {"breusch_pagan_p": float(het_breuschpagan(ols.resid, X)[1]),
                "jarque_bera_p": float(stats.jarque_bera(ols.resid).pvalue),
                "max_vif": float(max(variance_inflation_factor(X.values, j) for j in range(1, X.shape[1])))}
    return HedonicFit(
        params=ols.params, se_classic=ols.bse,
        se_robust=pd.Series(rob.bse, index=ols.params.index),
        cov_robust=pd.DataFrame(rob.cov_params(), index=ols.params.index, columns=ols.params.index),
        r2=float(ols.rsquared), adj_r2=float(ols.rsquared_adj), sigma=float(np.sqrt(ols.scale)),
        n=int(ols.nobs), df_resid=int(ols.df_resid), smear=float(np.mean(np.exp(ols.resid))),
        diagnostics=diag)


def predict_price(m: HedonicFit, df: pd.DataFrame) -> pd.Series:
    return np.exp(design(df) @ m.params) * m.smear


def cross_validate(df: pd.DataFrame, folds: int = 10, seed: int = 1) -> pd.DataFrame:
    """k-fold out-of-sample errors, against the usual shortcut of the same sector's
    median £psf times the flat's size."""
    df = df.reset_index(drop=True)
    hed, naive = np.zeros(len(df)), np.zeros(len(df))
    for tr, te in KFold(folds, shuffle=True, random_state=seed).split(df):
        train, test = df.iloc[tr], df.iloc[te]
        m = fit(train, diagnostics=False)
        hed[te] = predict_price(m, test).values / test.price_gbp.values - 1
        psf = train.groupby("sector").psf.median()
        naive[te] = psf.reindex(test.sector).values * test.size_sqft.values / test.price_gbp.values - 1
    return pd.DataFrame({"err_hedonic": hed, "err_sector_psf": naive,
                         "new_build": df.new_build, "era": df.era, "price_gbp": df.price_gbp})
