// Gridded irradiance (GHI) for the Jodhpur agrivoltaic notebook. Run in the Earth Engine Code Editor.
// TerraClimate 'srad' = downward surface shortwave radiation on a horizontal surface, ~4.6 km, monthly.
// Output: data/raw/ghi_terraclimate_jodhpur.tif (kWh/m2/day, 2015-2024 mean, EPSG:4326).
var bbox = ee.Geometry.Rectangle([71.7893, 25.8518, 73.8713, 27.6157], null, false);  // DEM grid extent
var ghi = ee.ImageCollection('IDAHO_EPSCOR/TERRACLIMATE')
  .filterDate('2015-01-01', '2025-01-01').select('srad').mean()
  .multiply(0.1)            // scale factor -> W/m2 (24 h mean)
  .multiply(24 / 1000)      // -> kWh/m2/day
  .rename('ghi_kwh_m2_day').toFloat();
print('GHI kWh/m2/day', ghi.reduceRegion({reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true),
  geometry: bbox, scale: 4638.3}));
// LULC check: the notebook's LULC raster uses ESA WorldCover classes (40 = cropland)
var wc = ee.ImageCollection('ESA/WorldCover/v200').first();
print('WorldCover cropland share of bbox', wc.eq(40).reduceRegion({reducer: ee.Reducer.mean(), geometry: bbox, scale: 100, maxPixels: 1e10}));
Map.centerObject(bbox, 8);
Map.addLayer(ghi, {min: 5.4, max: 5.7, palette: ['ffffcc', 'fd8d3c', 'bd0026']}, 'GHI (TerraClimate)');
print(ghi.getDownloadURL({name: 'ghi_terraclimate_jodhpur', region: bbox, scale: 4638.3, crs: 'EPSG:4326', format: 'GEO_TIFF'}));
