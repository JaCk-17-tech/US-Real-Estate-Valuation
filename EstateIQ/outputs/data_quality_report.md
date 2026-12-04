# EstateIQ Data Quality Report

## USA Real Estate Dataset (Listings) (`realtor-data.zip.csv`)

- **Total records**: 2,226,382
- **Columns**: 12
- **Valid records**: 2,224,553
- **Duplicate records**: 0
- **Price range (valid > 0)**: Min $1 | Median $325,000 | Mean $524,262 | Max $2,147,483,600
- **IQR Outliers**: {'price': 171600, 'bed': 118920, 'bath': 79075, 'acre_lot': 292418, 'house_size': 77850}
- **Columns with missing values (%)**: 10 columns
  - Top missing: `prev_sold_date` (32.98%), `house_size` (25.53%), `bath` (22.99%), `bed` (21.62%), `acre_lot` (14.62%), `street` (0.49%), `brokered_by` (0.2%), `price` (0.07%), `city` (0.06%), `zip_code` (0.01%)

## King County House Sales (Historical Transactions) (`kc_house_data.csv`)

- **Total records**: 21,613
- **Columns**: 21
- **Valid records**: 21,613
- **Duplicate records**: 0
- **Price range (valid > 0)**: Min $75,000 | Median $450,000 | Mean $540,088 | Max $7,700,000
- **IQR Outliers**: {'price': 1146, 'bedrooms': 546, 'bathrooms': 571, 'sqft_living': 572, 'sqft_lot': 2425}
- **Columns with missing values (%)**: 0 columns

## Ames Housing Dataset (Historical Transactions) (`AmesHousing.csv`)

- **Total records**: 2,930
- **Columns**: 82
- **Valid records**: 2,930
- **Duplicate records**: 0
- **Price range (valid > 0)**: Min $12,789 | Median $160,000 | Mean $180,796 | Max $755,000
- **IQR Outliers**: {'SalePrice': 137, 'Gr Liv Area': 75, 'Lot Area': 127, 'Total Bsmt SF': 123, 'Garage Area': 42}
- **Columns with missing values (%)**: 27 columns
  - Top missing: `Pool QC` (99.56%), `Misc Feature` (96.38%), `Alley` (93.24%), `Fence` (80.48%), `Mas Vnr Type` (60.58%), `Fireplace Qu` (48.53%), `Lot Frontage` (16.72%), `Garage Yr Blt` (5.43%), `Garage Finish` (5.43%), `Garage Qual` (5.43%)
