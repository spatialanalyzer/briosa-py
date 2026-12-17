"""The operations whose item inputs changed in compatibility 4.1.

Written by hand from the reviewed server contract. Each case names the method,
the RPC, the public parameter and both tag numbers, so a wrong method, parameter
or field can't agree with itself through the descriptors. TCP fixtures have
their own module, ``test_tcp_fixture_items``.
"""

from __future__ import annotations

from typing import Any, NamedTuple, cast

from briosa import (
    CollectionInstrumentId,
    CollectionItemName,
    CollectionObjectName,
    ColorizationOptions,
    FileReference,
    FitConstraintScalarOptions,
    ItemType,
    ObjectType,
    PointDeltaReportOptions,
    PointFilterInputType,
    ProjectionOptions,
    ScalarToleranceLimit,
    SurfaceAnalysisMode,
    ToleranceLimit,
    ToleranceScalarOptions,
    ToleranceVectorOptions,
    Transform,
)
from briosa import spatial_analyzer_values_pb2 as values
from briosa.protocol_identity import SPATIAL_ANALYZER_TARGET
from briosa.wave_b_operation_values import CollectionMachineId


class Input(NamedTuple):
    """One public item parameter and the two request fields that can carry it."""

    field: str
    tag: int
    legacy_tag: int
    kind: ItemType
    number: int
    repeated: bool = False
    optional: bool = False


class Arg(NamedTuple):
    """An unrelated argument whose public and wire values differ in type."""

    public: object
    wire: object


class Case(NamedTuple):
    method: str
    path: str
    items: dict[str, Input]
    others: dict[str, Any]


def case(method: str, path: str, items: dict[str, Input], /, **others: object) -> Case:
    return Case(method, path, items, others)


def relationship(tag: int) -> dict[str, Input]:
    declared = Input("relationship_item", tag, 1, ItemType.RELATIONSHIP, 30)
    return {"relationship_name": declared}


def node(tag: int, name: str = "calibration_appliance_node") -> dict[str, Input]:
    return {name: Input(f"{name}_item", tag, 1, ItemType.CALIBRATION_APPLIANCE_NODE, 5)}


def report(tag: int) -> dict[str, Input]:
    return {"report_name": Input("report_item", tag, 1, ItemType.SA_REPORT, 32)}


def obj(name: str, kind: ObjectType, number: int) -> Arg:
    """An input that stays an object reference, with its object type number."""
    return Arg(
        CollectionObjectName(collection_name="O", object_name=name, object_type=kind),
        values.CollectionObjectName(
            collection_name="O", object_name=name, object_type=cast(Any, number)
        ),
    )


FILE = Arg(
    FileReference(path=r"C:\r"),
    values.FileReference(path=r"C:\r", embedded_file=False),
)
INSTRUMENT = Arg(
    CollectionInstrumentId(collection_name="I", instrument_id=7),
    values.CollectionInstrumentId(collection_name="I", instrument_id=7),
)
LIMIT = values.ScalarToleranceLimit(enabled=True, value=0.5)
NO_LIMIT = values.ScalarToleranceLimit(enabled=False, value=0.0)
FIT = Arg(
    FitConstraintScalarOptions(high=ScalarToleranceLimit(enabled=True, value=0.5)),
    values.FitConstraintScalarOptions(high=LIMIT, low=NO_LIMIT),
)
OTHER_FIT = Arg(
    FitConstraintScalarOptions(low=ScalarToleranceLimit(enabled=True, value=0.5)),
    values.FitConstraintScalarOptions(high=NO_LIMIT, low=LIMIT),
)
SCALAR = Arg(
    ToleranceScalarOptions(high=ScalarToleranceLimit(enabled=True, value=0.5)),
    values.ToleranceScalarOptions(high=LIMIT, low=NO_LIMIT),
)
_OFF = values.ToleranceLimit(enabled=False, value=0.0)
VECTOR = Arg(
    ToleranceVectorOptions(low_y=ToleranceLimit(enabled=True, value=0.25)),
    values.ToleranceVectorOptions(
        high_x=_OFF,
        high_y=_OFF,
        high_z=_OFF,
        high_magnitude=_OFF,
        low_x=_OFF,
        low_y=values.ToleranceLimit(enabled=True, value=0.25),
        low_z=_OFF,
        low_magnitude=_OFF,
    ),
)
MATRIX = tuple(float(index) for index in range(16))
COLORS = Arg(
    ColorizationOptions(draw_tubes=True, vector_width=3),
    values.ColorizationOptions(
        color_range_method=values.COLOR_RANGE_METHOD_CONTINUOUS,
        base_high_color=values.BASE_COLOR_TYPE_BLUE,
        base_mid_color=values.BASE_MID_COLOR_TYPE_GREEN,
        base_low_color=values.BASE_COLOR_TYPE_RED,
        draw_tubes=True,
        draw_arrowheads=True,
        indicate_values=False,
        vector_magnification=100.0,
        vector_width=3,
        draw_blotches=False,
        blotch_size=0.1,
        show_out_of_tolerance_only=False,
        show_color_bar_in_view=False,
        show_color_bar_percentages=True,
        show_color_bar_fractions=False,
        high_saturation_limit=0.5,
        low_saturation_limit=-0.5,
        high_tolerance=0.03,
        low_tolerance=-0.03,
    ),
)
REPORT_OPTIONS = Arg(
    PointDeltaReportOptions(details_format="All", show_point_a=False),
    values.PointDeltaReportOptions(
        coordinate_system=values.COORDINATE_SYSTEM_TYPE_CARTESIAN,
        details_format="All",
        show_point_a=False,
        show_point_b=True,
        show_delta=True,
        show_magnitude=True,
        show_component_1=True,
        show_component_2=True,
        show_component_3=True,
        sort_point_names=False,
        show_tolerance_fields=True,
        colorize_in_tolerance_fields=True,
    ),
)
PROJECTION = Arg(
    ProjectionOptions(projection_type="Probe", ignore_edge_projections=True),
    values.ProjectionOptions(
        projection_type="Probe",
        ignore_edge_projections=True,
        override_target_offsets=False,
        override_target_offsets_value=0.0,
        add_extra_material_thickness=False,
        extra_material_thickness_value=0.0,
    ),
)
# SA 2024 has no vector group prefix on the two auto-vector operations.
PREFIX: dict[str, object] = (
    {"use_vector_group_custom_prefix": True, "vector_group_custom_prefix": "VP"}
    if SPATIAL_ANALYZER_TARGET == "2026.1.0529.7"
    else {}
)

DIMENSION = {"dimension_name": Input("dimension_item", 2, 1, ItemType.DIMENSION, 16)}
SCALE_BAR = {"scale_bar_name": Input("scale_bar_item", 2, 1, ItemType.SCALE_BAR, 34)}
TEMPLATE = ItemType.SA_REPORT_TEMPLATE

CASES = [
    case("delete_dimension", "DimensionOperations/DeleteDimension", DIMENSION),
    case("get_dimension_value", "DimensionOperations/GetDimensionValue", DIMENSION),
    case(
        "delete_event",
        "EventOperations/DeleteEvent",
        {"event_name": Input("event_item", 2, 1, ItemType.EVENT, 18)},
    ),
    case(
        "rename_event",
        "EventOperations/RenameEvent",
        {
            "original_event_name": Input(
                "original_event_item", 4, 1, ItemType.EVENT, 18
            ),
            "new_event_name": Input("new_event_item", 5, 2, ItemType.EVENT, 18),
        },
        overwrite_if_exists=True,
    ),
    case("delete_scale_bar", "ScaleBarOperations/DeleteScaleBar", SCALE_BAR),
    case("get_scale_bar_stats", "ScaleBarOperations/GetScaleBarStats", SCALE_BAR),
    case(
        "locate_instrument_best_fit_nominal_geometry",
        "InstrumentOperations/LocateInstrumentBestFitNominalGeometry",
        {
            "geometry_relationships": Input(
                "geometry_relationship_items",
                16,
                2,
                ItemType.RELATIONSHIP,
                30,
                repeated=True,
            )
        },
        instrument=INSTRUMENT,
        show_interface=True,
        rms_tolerance=0.5,
        maximum_absolute_tolerance=0.75,
        allow_scale=True,
        allow_x=False,
        allow_y=True,
        allow_z=False,
        allow_rx=True,
        allow_ry=False,
        allow_rz=True,
        lock_degrees_of_freedom=True,
        generate_event=True,
        csv_report=FILE,
    ),
    # Reports, charts and templates.
    case(
        "add_item_to_sa_report_at_location",
        "ReportingOperations/AddItemToSaReportAtLocation",
        {**report(7), "item_name": Input("item", 8, 2, ItemType.EVENT, 18)},
        page_number=3,
        horizontal_location=1.5,
        vertical_location=2.5,
        show_report=True,
    ),
    case(
        "append_items_to_sa_report",
        "ReportingOperations/AppendItemsToSaReport",
        {
            **report(5),
            "items_to_report": Input(
                "report_items", 6, 2, ItemType.EVENT, 18, repeated=True
            ),
        },
        show_report=True,
        begin_on_new_page=True,
    ),
    case(
        "combine_sa_reports",
        "ReportingOperations/CombineSaReports",
        {
            "output_sa_report_name": Input(
                "output_sa_report_item", 4, 2, ItemType.SA_REPORT, 32
            )
        },
        # This list already held items in 4.0 and keeps its field.
        sa_reports_to_combine=Arg(
            [CollectionItemName(collection_name="P", item_name="Source")],
            [values.CollectionItemName(collection_name="P", item_name="Source")],
        ),
        show_report=True,
    ),
    case(
        "delete_chart",
        "ReportingOperations/DeleteChart",
        {"chart_name": Input("chart_item", 2, 1, ItemType.CHART, 7)},
    ),
    case("delete_sa_report", "ReportingOperations/DeleteSaReport", report(2)),
    case(
        "delete_sa_report_template",
        "ReportingOperations/DeleteSaReportTemplate",
        {"report_template_name": Input("report_template_item", 2, 1, TEMPLATE, 33)},
    ),
    case(
        "generate_update_templated_report",
        "ReportingOperations/GenerateUpdateTemplatedReport",
        {"report_template": Input("report_template_item", 2, 1, TEMPLATE, 33)},
    ),
    case(
        "make_new_sa_report",
        "ReportingOperations/MakeNewSaReport",
        {
            "new_sa_report_name": Input(
                "new_sa_report_item", 3, 1, ItemType.SA_REPORT, 32
            ),
            "sa_report_template": Input(
                "sa_report_template_item", 4, 2, TEMPLATE, 33, optional=True
            ),
        },
    ),
    case(
        "output_sa_report_to_excel",
        "ReportingOperations/OutputSaReportToExcel",
        report(4),
        file_name=FILE,
        show_file=True,
    ),
    case(
        "output_sa_report_to_pdf",
        "ReportingOperations/OutputSaReportToPdf",
        report(4),
        file_name=FILE,
        show_pdf=True,
    ),
    case(
        "quick_report",
        "ReportingOperations/QuickReport",
        {"item_name": Input("item", 4, 1, ItemType.EVENT, 18)},
        # A plain string here, unlike the other report names.
        report_name="Quick",
        open_report=True,
    ),
    case(
        "set_relationship_report_options",
        "ReportingOperations/SetRelationshipReportOptions",
        relationship(3),
        report_options=REPORT_OPTIONS,
    ),
    case(
        "show_hide_relationship_watch",
        "ViewControl/ShowHideRelationshipWatch",
        {
            **relationship(8),
            "relationship_watch_window_properties": Input(
                "relationship_watch_window_properties_item", 9, 3, ItemType.TABLE, 39
            ),
        },
        show_relationship_watch=True,
        window_top_left_x_position=11,
        window_top_left_y_position=12,
        window_width=13,
        window_height=14,
    ),
    # Relationships.
    case(
        "geom_relationship_reuse_ignored_input_points",
        "RelationshipOperations/GeomRelationshipReuseIgnoredInputPoints",
        relationship(2),
    ),
    case(
        "get_geom_relationship_auto_vectors",
        "RelationshipOperations/GetGeomRelationshipAutoVectors",
        relationship(2),
    ),
    case(
        "get_geom_relationship_cardinal_points",
        "RelationshipOperations/GetGeomRelationshipCardinalPoints",
        relationship(2),
    ),
    case(
        "get_geom_relationship_criteria",
        "RelationshipOperations/GetGeomRelationshipCriteria",
        relationship(3),
        criteria="Radius",
    ),
    case(
        "get_geom_relationship_measured_avg_point",
        "RelationshipOperations/GetGeomRelationshipMeasuredAvgPoint",
        relationship(2),
    ),
    case(
        "get_geom_relationship_measured_geometry",
        "RelationshipOperations/GetGeomRelationshipMeasuredGeometry",
        relationship(2),
    ),
    case(
        "get_geom_relationship_nominal_avg_point",
        "RelationshipOperations/GetGeomRelationshipNominalAvgPoint",
        relationship(2),
    ),
    case(
        "get_geom_relationship_nominal_geometry",
        "RelationshipOperations/GetGeomRelationshipNominalGeometry",
        relationship(2),
    ),
    case(
        "get_geom_relationship_point_list",
        "RelationshipOperations/GetGeomRelationshipPointList",
        relationship(2),
    ),
    case(
        "get_geom_relationship_projection_plane",
        "RelationshipOperations/GetGeomRelationshipProjectionPlane",
        relationship(2),
    ),
    case(
        "get_pipe_relationship_cut_status",
        "RelationshipOperations/GetPipeRelationshipCutStatus",
        relationship(2),
    ),
    case(
        "get_pipe_relationship_properties",
        "RelationshipOperations/GetPipeRelationshipProperties",
        relationship(2),
    ),
    case(
        "get_pipe_relationship_weights",
        "RelationshipOperations/GetPipeRelationshipWeights",
        relationship(2),
    ),
    case(
        "get_relationship_projection_options",
        "RelationshipOperations/GetRelationshipProjectionOptions",
        relationship(2),
    ),
    case(
        "get_relationship_reporting_frame",
        "RelationshipOperations/GetRelationshipReportingFrame",
        relationship(2),
    ),
    case(
        "get_relationship_sub_sampling_options",
        "RelationshipOperations/GetRelationshipSubSamplingOptions",
        relationship(2),
    ),
    case(
        "get_relationship_tolerance_scalar_type",
        "RelationshipOperations/GetRelationshipToleranceScalarType",
        relationship(2),
    ),
    case(
        "get_relationship_tolerance_vector_type",
        "RelationshipOperations/GetRelationshipToleranceVectorType",
        relationship(2),
    ),
    case(
        "get_relationship_type",
        "RelationshipOperations/GetRelationshipType",
        relationship(2),
    ),
    case(
        "get_relationship_weighting",
        "RelationshipOperations/GetRelationshipWeighting",
        relationship(2),
    ),
    case(
        "make_pipe_fitting_relationship",
        "RelationshipOperations/MakePipeFittingRelationship",
        relationship(4),
        pipe_1_object_name=obj("Pipe 1", ObjectType.CYLINDER, 9),
        pipe_2_object_name=obj("Pipe 2", ObjectType.PLANE, 17),
    ),
    case(
        "make_pipe_relationship_cut",
        "RelationshipOperations/MakePipeRelationshipCut",
        relationship(8),
        pipe_1_make_cut=True,
        pipe_1_create_frame=False,
        pipe_1_frame_name=obj("Frame 1", ObjectType.FRAME, 12),
        pipe_2_make_cut=False,
        pipe_2_create_frame=True,
        pipe_2_frame_name=obj("Frame 2", ObjectType.FRAME, 12),
    ),
    case(
        "pipe_relationship_force_cut_to_frame",
        "RelationshipOperations/PipeRelationshipForceCutToFrame",
        relationship(6),
        pipe_1_force_cut_to_frame=True,
        pipe_1_frame_name=obj("Frame 1", ObjectType.FRAME, 12),
        pipe_2_force_cut_to_frame=False,
        pipe_2_frame_name=obj("Frame 2", ObjectType.FRAME, 12),
    ),
    case(
        "set_geom_relationship_auto_vectors_nominal_avn",
        "RelationshipOperations/SetGeomRelationshipAutoVectorsNominalAvn",
        relationship(6),
        create_auto_vectors_avn=True,
        points_type=Arg(
            PointFilterInputType.INPUT_POINTS,
            values.POINT_FILTER_INPUT_TYPE_INPUT_POINTS,
        ),
        **PREFIX,
    ),
    case(
        "set_geom_relationship_cardinal_points",
        "RelationshipOperations/SetGeomRelationshipCardinalPoints",
        relationship(5),
        create_cardinal_pts_when_fitting=True,
        prefix_cardinal_pts_name_with_rel_name=False,
        cardinal_pts_group_name="Cardinal",
    ),
    case(
        "set_geom_relationship_criteria",
        "RelationshipOperations/SetGeomRelationshipCriteria",
        relationship(7),
        criteria="Radius",
        show_in_report=True,
        tolerance_options=SCALAR,
        optimization_delta_weight=1.5,
        optimization_out_of_tolerance_weight=2.5,
    ),
    case(
        "set_geom_relationship_measured_geometry",
        "RelationshipOperations/SetGeomRelationshipMeasuredGeometry",
        relationship(3),
        measured_geometry=obj("Measured", ObjectType.PLANE, 17),
    ),
    case(
        "set_geom_relationship_nominal_geometry",
        "RelationshipOperations/SetGeomRelationshipNominalGeometry",
        relationship(4),
        compare_to_nominal=True,
        nominal_geometry=obj("Nominal", ObjectType.PLANE, 17),
    ),
    case(
        "set_geom_relationship_projection_plane",
        "RelationshipOperations/SetGeomRelationshipProjectionPlane",
        relationship(4),
        project_to_plane=True,
        projection_plane_name=obj("Projection", ObjectType.PLANE, 17),
    ),
    case(
        "set_object_to_object_direction_relationship_fit_constraints",
        "RelationshipOperations/SetObjectToObjectDirectionRelationshipFitConstraints",
        relationship(4),
        angle_between_vectors_fit_constraints=FIT,
        mutual_perpendicular_length_fit_constraints=OTHER_FIT,
    ),
    case(
        "set_pipe_relationship_segment_properties",
        "RelationshipOperations/SetPipeRelationshipSegmentProperties",
        relationship(10),
        pipe_1_inner_diameter=1.0,
        pipe_1_outer_diameter=2.0,
        pipe_1_cut_begin=3.0,
        pipe_1_cut_end=4.0,
        pipe_2_inner_diameter=5.0,
        pipe_2_outer_diameter=6.0,
        pipe_2_cut_begin=7.0,
        pipe_2_cut_end=8.0,
    ),
    case(
        "set_relationship_auto_vectors_fit_avf",
        "RelationshipOperations/SetRelationshipAutoVectorsFitAvf",
        relationship(5),
        create_auto_vectors_avf=True,
        **PREFIX,
    ),
    case(
        "set_relationship_desired_meas_count",
        "RelationshipOperations/SetRelationshipDesiredMeasCount",
        relationship(3),
        desired_measurement_count=9,
    ),
    case(
        "set_relationship_fit_constraints_scalar_type",
        "RelationshipOperations/SetRelationshipFitConstraintsScalarType",
        relationship(3),
        fit_constraint_options=FIT,
    ),
    case(
        "set_relationship_orientation_fit_constraints_vector_type",
        "RelationshipOperations/SetRelationshipOrientationFitConstraintsVectorType",
        relationship(3),
        orientation_vector_constraint=VECTOR,
    ),
    case(
        "set_relationship_position_fit_constraints_vector_type",
        "RelationshipOperations/SetRelationshipPositionFitConstraintsVectorType",
        relationship(3),
        position_vector_constraint=VECTOR,
    ),
    case(
        "set_relationship_projection_options",
        "RelationshipOperations/SetRelationshipProjectionOptions",
        relationship(3),
        projection_options=PROJECTION,
    ),
    case(
        "set_relationship_reporting_frame",
        "RelationshipOperations/SetRelationshipReportingFrame",
        relationship(3),
        reporting_frame=obj("Reporting", ObjectType.FRAME, 12),
    ),
    case(
        "set_relationship_sub_sampling_options",
        "RelationshipOperations/SetRelationshipSubSamplingOptions",
        relationship(6),
        use_every_ith_point=True,
        i_value=4,
        use_no_more_than_n_points=False,
        n_value=5,
    ),
    case(
        "set_relationship_tolerance_scalar_type",
        "RelationshipOperations/SetRelationshipToleranceScalarType",
        relationship(3),
        tolerance_options=SCALAR,
    ),
    case(
        "set_relationship_tolerance_vector_type",
        "RelationshipOperations/SetRelationshipToleranceVectorType",
        relationship(3),
        vector_tolerance=VECTOR,
    ),
    case(
        "set_relationship_voxel_cloud_display",
        "RelationshipOperations/SetRelationshipVoxelCloudDisplay",
        relationship(9),
        enable_voxel_cloud_display=True,
        voxel_size=0.5,
        min_pts_count_per_voxel=6,
        voxel_rendering_diameter=0.75,
        surface_analysis_mode=Arg(
            SurfaceAnalysisMode.CURVATURE, values.SURFACE_ANALYSIS_MODE_CURVATURE
        ),
        colorization_options=COLORS,
        show_color_bar_in_view=True,
    ),
    case(
        "set_relationship_weighting",
        "RelationshipOperations/SetRelationshipWeighting",
        relationship(3),
        weight=0.25,
    ),
    # Calibration appliance nodes.
    case(
        "add_calibration_appliance_node",
        "RobotCalibrationApplianceNodeOperations/AddCalibrationApplianceNode",
        node(2, "calibration_appliance_node_to_add"),
    ),
    case(
        "delete_calibration_appliance_node",
        "RobotCalibrationApplianceNodeOperations/DeleteCalibrationApplianceNode",
        node(2, "calibration_appliance_node_to_delete"),
    ),
    case(
        "clear_calibration_appliance_node_trap_manager_requests",
        "RobotCalibrationApplianceNodeOperations/"
        "ClearCalibrationApplianceNodeTrapManagerRequests",
        node(2),
    ),
    case(
        "connect_disconnect_calibration_appliance_node",
        "RobotCalibrationApplianceNodeOperations/"
        "ConnectDisconnectCalibrationApplianceNode",
        node(3),
        connect=True,
    ),
    case(
        "enable_disable_calibration_appliance_node_instrument_auto_point",
        "RobotCalibrationApplianceNodeOperations/"
        "EnableDisableCalibrationApplianceNodeInstrumentAutoPoint",
        node(3),
        enable_instrument_auto_point=True,
    ),
    case(
        "enable_disable_calibration_appliance_node_trap_manager",
        "RobotCalibrationApplianceNodeOperations/"
        "EnableDisableCalibrationApplianceNodeTrapManager",
        node(3),
        enable=True,
    ),
    case(
        "get_calibration_appliance_node_integer_value",
        "RobotCalibrationApplianceNodeOperations/"
        "GetCalibrationApplianceNodeIntegerValue",
        node(3),
        index_offset=2,
    ),
    case(
        "get_calibration_appliance_node_real_value",
        "RobotCalibrationApplianceNodeOperations/GetCalibrationApplianceNodeRealValue",
        node(3),
        index_offset=2,
    ),
    case(
        "get_calibration_appliance_node_status",
        "RobotCalibrationApplianceNodeOperations/GetCalibrationApplianceNodeStatus",
        node(2),
    ),
    case(
        "set_calibration_appliance_node_calibration_appliance_ip_address",
        "RobotCalibrationApplianceNodeOperations/"
        "SetCalibrationApplianceNodeCalibrationApplianceIpAddress",
        node(3),
        calibration_appliance_ip_address="192.0.2.1",
    ),
    case(
        "set_calibration_appliance_node_display_robot",
        "RobotCalibrationApplianceNodeOperations/"
        "SetCalibrationApplianceNodeDisplayRobot",
        node(3),
        machine_id=Arg(
            CollectionMachineId(collection_name="M", machine_id=8),
            values.CollectionMachineId(collection_name="M", machine_id=8),
        ),
    ),
    case(
        "set_calibration_appliance_node_instrument",
        "RobotCalibrationApplianceNodeOperations/SetCalibrationApplianceNodeInstrument",
        node(3),
        instrument=INSTRUMENT,
    ),
    case(
        "set_calibration_appliance_node_instrument_dwell_time",
        "RobotCalibrationApplianceNodeOperations/"
        "SetCalibrationApplianceNodeInstrumentDwellTime",
        node(3),
        measurement_dwell_time=1.5,
    ),
    case(
        "set_calibration_appliance_node_integer_value",
        "RobotCalibrationApplianceNodeOperations/"
        "SetCalibrationApplianceNodeIntegerValue",
        node(4),
        index_offset=2,
        integer_value=3,
    ),
    case(
        "set_calibration_appliance_node_measurement_frame",
        "RobotCalibrationApplianceNodeOperations/"
        "SetCalibrationApplianceNodeMeasurementFrame",
        node(3),
        measurement_reference_frame=obj("Reference", ObjectType.FRAME, 12),
    ),
    case(
        "set_calibration_appliance_node_measurement_offset_transform",
        "RobotCalibrationApplianceNodeOperations/"
        "SetCalibrationApplianceNodeMeasurementOffsetTransform",
        node(3),
        measurement_offset_transform=Arg(
            Transform(values=MATRIX), values.Transform(values=MATRIX)
        ),
    ),
    case(
        "set_calibration_appliance_node_measurement_point_group",
        "RobotCalibrationApplianceNodeOperations/"
        "SetCalibrationApplianceNodeMeasurementPointGroup",
        node(3),
        point_group_name=obj("Points", ObjectType.POINT_GROUP, 18),
    ),
    case(
        "set_calibration_appliance_node_measurement_profile",
        "RobotCalibrationApplianceNodeOperations/"
        "SetCalibrationApplianceNodeMeasurementProfile",
        node(3),
        measurement_profile="Profile",
    ),
    case(
        "set_calibration_appliance_node_measurement_target",
        "RobotCalibrationApplianceNodeOperations/"
        "SetCalibrationApplianceNodeMeasurementTarget",
        node(3),
        measurement_target="Target",
    ),
    case(
        "set_calibration_appliance_node_real_value",
        "RobotCalibrationApplianceNodeOperations/SetCalibrationApplianceNodeRealValue",
        node(4),
        index_offset=2,
        real_value=3.5,
    ),
    case(
        "set_calibration_appliance_node_trapping_node_id",
        "RobotCalibrationApplianceNodeOperations/"
        "SetCalibrationApplianceNodeTrappingNodeId",
        node(3),
        trapping_node_id=4,
    ),
    case(
        "skip_calibration_appliance_node_measurement",
        "RobotCalibrationApplianceNodeOperations/"
        "SkipCalibrationApplianceNodeMeasurement",
        node(2),
    ),
    case(
        "update_calibration_appliance_node_display_robot_joints",
        "RobotCalibrationApplianceNodeOperations/"
        "UpdateCalibrationApplianceNodeDisplayRobotJoints",
        node(3),
        enable_display_robot_joint_updates=True,
    ),
]

# Names that the review did not confirm as items. They keep their object type.
UNCONFIRMED: dict[str, tuple[str, ...]] = {
    "add_custom_table_to_sa_report": ("report_name", "table_name"),
    "clear_custom_table": ("table_name",),
    "construct_vector_group_from_relationship": ("relationship_name",),
    "define_report_template": ("items_to_report", "report_template_name"),
    "delete_custom_table": ("table_name",),
    "geom_relationship_ignore_input_points": ("relationship_name",),
    "get_calibration_appliance_node_data": ("calibration_appliance_node",),
    "get_custom_table_cell_double": ("table_name",),
    "get_custom_table_cell_string": ("table_name",),
    "get_relationship_fit_constraints_scalar_type": ("relationship_name",),
    "get_relationship_outlier_rejection_scalar_type": ("relationship_name",),
    "make_custom_table": ("table_name",),
    "set_calibration_appliance_node_data": ("calibration_appliance_node",),
    "set_custom_table_cell_color": ("table_name",),
    "set_custom_table_cell_double": ("table_name",),
    "set_custom_table_cell_font": ("table_name",),
    "set_custom_table_cell_string": ("table_name",),
    "set_custom_table_header_cell": ("table_name",),
    "set_custom_table_header_row": ("table_name",),
    "set_custom_table_title": ("table_name",),
    "set_geom_relationship_nominal_avg_point": ("relationship_name",),
    "set_pipe_relationship_weights": ("relationship_name",),
    "set_relationship_outlier_rejection_scalar_type": ("relationship_name",),
}
if SPATIAL_ANALYZER_TARGET == "2026.1.0529.7":
    UNCONFIRMED |= {
        "set_geom_relationship_auto_measure_nominal_feature": ("relationship_name",),
        "set_relationship_sigmoidal_gap_fit_constraints": ("relationship_name",),
    }
