import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.actions import EmitEvent
from launch.actions import OpaqueFunction
from launch.actions import RegisterEventHandler
from launch.events import matches_action
from launch.substitutions import LaunchConfiguration
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import LifecycleNode
from launch_ros.actions import Node
from launch_ros.descriptions import ParameterFile
from launch_ros.event_handlers import OnStateTransition
from launch_ros.events.lifecycle import ChangeState
from launch_ros.substitutions import FindPackageShare
from lifecycle_msgs.msg import Transition

MAPS_DIR = os.path.expanduser('~/maps')


# Mapping continues the given map from ~/maps; without one, slam_toolbox starts a fresh map.
def slam_toolbox_node(context):
    slam_config = PathJoinSubstitution(
        [FindPackageShare('roombot_bringup'), 'config', 'slam_toolbox.yaml']
    )
    parameters = [slam_config]
    map_name = LaunchConfiguration('map').perform(context)
    if map_name:
        parameters.append({'map_file_name': os.path.join(MAPS_DIR, map_name)})
        # Continue at a given map pose instead of the map's first node (map_start_at_dock).
        start_pose = LaunchConfiguration('start_pose').perform(context)
        if start_pose:
            parameters.append(
                {'map_start_pose': [float(v) for v in start_pose.split(',')]}
            )

    slam_toolbox = LifecycleNode(
        package='slam_toolbox',
        executable='async_slam_toolbox_node',
        name='slam_toolbox',
        namespace='',
        output='screen',
        parameters=parameters,
    )

    # Configure and activate like slam_toolbox's online_async_launch.py. The Nav2 lifecycle
    # manager cannot manage it: activation with a bond fails with bad_weak_ptr.
    configure = EmitEvent(event=ChangeState(
        lifecycle_node_matcher=matches_action(slam_toolbox),
        transition_id=Transition.TRANSITION_CONFIGURE,
    ))
    activate = RegisterEventHandler(OnStateTransition(
        target_lifecycle_node=slam_toolbox,
        start_state='configuring',
        goal_state='inactive',
        entities=[EmitEvent(event=ChangeState(
            lifecycle_node_matcher=matches_action(slam_toolbox),
            transition_id=Transition.TRANSITION_ACTIVATE,
        ))],
    ))

    return [slam_toolbox, activate, configure]


def generate_launch_description():
    # Navigation while mapping; needs the hardware stack (roombot) to be running.
    # Velocity commands go to cmd_vel, the input of the stack's velocity smoother.
    nav2_config = ParameterFile(
        PathJoinSubstitution(
            [FindPackageShare('roombot_bringup'), 'config', 'nav2.yaml']
        ),
        allow_substs=True,
    )

    def nav2_node(package, executable, parameters=(nav2_config,)):
        return Node(
            package=package,
            executable=executable,
            name=executable,
            output='screen',
            parameters=list(parameters),
        )

    # controller:=mppi (default) overlays nav2_mppi.yaml, replacing the RPP controller.
    def controller_server(context):
        parameters = [nav2_config]
        if LaunchConfiguration('controller').perform(context) == 'mppi':
            parameters.append(PathJoinSubstitution(
                [FindPackageShare('roombot_bringup'), 'config', 'nav2_mppi.yaml']
            ))
        return [nav2_node('nav2_controller', 'controller_server', parameters)]

    lifecycle_manager = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager',
        name='lifecycle_manager_navigation',
        output='screen',
        parameters=[nav2_config],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'map', default_value='',
            description='Map name in ~/maps to continue; empty starts a fresh map',
        ),
        DeclareLaunchArgument(
            'start_pose', default_value='',
            description='Robot pose "x,y,yaw" in the given map; empty starts at its first node',
        ),
        DeclareLaunchArgument(
            'controller', default_value='mppi', choices=['rpp', 'mppi'],
            description='Path following controller',
        ),
        OpaqueFunction(function=slam_toolbox_node),
        OpaqueFunction(function=controller_server),
        nav2_node('nav2_planner', 'planner_server'),
        nav2_node('nav2_behaviors', 'behavior_server'),
        nav2_node('nav2_bt_navigator', 'bt_navigator'),
        lifecycle_manager,
    ])
