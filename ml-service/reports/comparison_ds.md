## Perbandingan model — data: ds

Walk-forward, 120 hari kerja terakhir per bahan sebagai data uji, model dilatih ulang setiap 5 hari uji (hari stockout tidak dinilai).

| Bahan | Model | MAE | RMSE | MAPE (%) |
|---|---|---|---|---|
| ING-CUP-14 | moving_average_7d | 0.3082 | 0.3824 | 37.31 |
| ING-CUP-14 | random_forest | 0.2752 | 0.363 | 28.73 |
| ING-CUP-14 | xgboost | 0.2805 | 0.3682 | 29.77 |
| ING-CUP-14 | sarima | 0.2833 | 0.3702 | 33.57 |
| ING-CUP-22 | moving_average_7d | 0.4804 | 0.6005 | 32.7 |
| ING-CUP-22 | random_forest | 0.4412 | 0.5373 | 27.46 |
| ING-CUP-22 | xgboost | 0.4269 | 0.5413 | 26.03 |
| ING-CUP-22 | sarima | 0.4589 | 0.5654 | 30.45 |
| ING-ESKRIM | moving_average_7d | 0.1319 | 0.1643 | 39.43 |
| ING-ESKRIM | random_forest | 0.1245 | 0.1589 | 31.61 |
| ING-ESKRIM | xgboost | 0.1238 | 0.1609 | 31.9 |
| ING-ESKRIM | sarima | 0.1258 | 0.1605 | 33.33 |
| ING-POWDER | moving_average_7d | 1.0214 | 1.2766 | 33.41 |
| ING-POWDER | random_forest | 0.9264 | 1.1623 | 27.67 |
| ING-POWDER | xgboost | 0.8935 | 1.1461 | 26.12 |
| ING-POWDER | sarima | 0.9248 | 1.1823 | 30.04 |
| ING-SUSU | moving_average_7d | 7.9685 | 9.783 | 32.19 |
| ING-SUSU | random_forest | 7.2417 | 8.7845 | 27.01 |
| ING-SUSU | xgboost | 7.1251 | 8.9862 | 25.75 |
| ING-SUSU | sarima | 7.4011 | 9.1598 | 28.89 |

**MAE relatif terhadap baseline** (rata-rata semua bahan, < 1 berarti lebih baik dari baseline):

| Model | MAE relatif |
|---|---|
| moving_average_7d | 1.0 |
| random_forest | 0.9142 |
| xgboost | 0.9013 |
| sarima | 0.9325 |

**Pengaruh tuning** (MAE relatif pada data uji):

| Model | Parameter default | Parameter hasil tuning | Default | Tuned |
|---|---|---|---|---|
| random_forest | `{'n_estimators': 100, 'max_depth': None, 'min_samples_leaf': 1}` | `{'n_estimators': 100, 'max_depth': 6, 'min_samples_leaf': 1}` | 0.9213 | 0.9142 |
| xgboost | `{'n_estimators': 150, 'max_depth': 3, 'learning_rate': 0.1}` | `{'n_estimators': 150, 'max_depth': 2, 'learning_rate': 0.05}` | 0.9629 | 0.9013 |

**Model terpilih:** `xgboost`
