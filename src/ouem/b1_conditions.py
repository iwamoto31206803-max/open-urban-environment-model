"""Fixed artificial sun and CPU evaluation options inherited by B1."""

AZIMUTH, ELEVATION, DNI = 135., 35., 800.
B1_OPTIONS = dict(tree_k=.6, tree_lad=1., view_point_height=1.5,
                  include_building_roofs=False, show_plot=False)
B1 = dict(azimuth_degrees_ori=AZIMUTH, elevation_degrees=ELEVATION,
          direct_normal_irradiance=DNI, **B1_OPTIONS)
