from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import Command
from launch.substitutions import FindExecutable
from launch.substitutions import LaunchConfiguration
from launch.substitutions import NotSubstitution
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    roomba_config = PathJoinSubstitution(
        [FindPackageShare('roombot_bringup'), 'config', 'roomba_675.yaml']
    )

    # The driver receives cmd_vel only through the velocity smoother.
    # It publishes odom -> base_footprint itself only when the EKF is not running.
    create_driver = Node(
        package='create_driver',
        executable='create_driver',
        name='create_driver',
        output='screen',
        parameters=[
            roomba_config,
            {
                'robot_model': 'CREATE_2',
                'publish_tf': ParameterValue(
                    NotSubstitution(LaunchConfiguration('ekf')), value_type=bool
                ),
            },
        ],
        remappings=[('cmd_vel', 'cmd_vel_smoothed')],
    )

    smoother_config = PathJoinSubstitution(
        [FindPackageShare('roombot_bringup'), 'config', 'velocity_smoother.yaml']
    )

    velocity_smoother = Node(
        package='nav2_velocity_smoother',
        executable='velocity_smoother',
        name='velocity_smoother',
        output='screen',
        parameters=[smoother_config],
    )

    velocity_smoother_lifecycle = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager',
        name='lifecycle_manager_velocity_smoother',
        output='screen',
        parameters=[smoother_config],
    )

    robot_xacro = PathJoinSubstitution(
        [FindPackageShare('roombot_bringup'), 'urdf', 'create_2_with_lidar.urdf.xacro']
    )
    robot_description = ParameterValue(
        Command([FindExecutable(name='xacro'), ' ', robot_xacro]),
        value_type=str,
    )

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{'robot_description': robot_description}],
    )

    bno085_config = PathJoinSubstitution(
        [FindPackageShare('roombot_bringup'), 'config', 'bno085_i2c.yaml']
    )

    bno085_driver = Node(
        package='bno08x_driver',
        executable='bno08x_driver',
        name='bno08x_driver',
        output='screen',
        parameters=[bno085_config],
        condition=IfCondition(LaunchConfiguration('imu')),
    )

    rplidar_config = PathJoinSubstitution(
        [FindPackageShare('roombot_bringup'), 'config', 'rplidar_c1.yaml']
    )

    rplidar_driver = Node(
        package='lgdx_rplidar_c1',
        executable='rplidar_c1_node',
        name='rplidar_c1_node',
        output='screen',
        parameters=[rplidar_config],
        remappings=[('scan', 'scan_raw')],
        condition=IfCondition(LaunchConfiguration('lidar')),
    )

    laser_filter_config = PathJoinSubstitution(
        [FindPackageShare('roombot_bringup'), 'config', 'laser_filter.yaml']
    )

    laser_filter = Node(
        package='laser_filters',
        executable='scan_to_scan_filter_chain',
        name='scan_to_scan_filter_chain',
        output='screen',
        parameters=[laser_filter_config],
        remappings=[('scan', 'scan_raw'), ('scan_filtered', 'scan')],
        condition=IfCondition(LaunchConfiguration('lidar')),
    )

    ekf_config = PathJoinSubstitution(
        [FindPackageShare('roombot_bringup'), 'config', 'ekf.yaml']
    )

    # Publishes odom -> base_footprint; create_driver publish_tf is disabled.
    ekf = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[ekf_config],
        condition=IfCondition(LaunchConfiguration('ekf')),
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'imu', default_value='true', description='Start the BNO085 IMU driver',
        ),
        DeclareLaunchArgument(
            'lidar', default_value='true',
            description='Start the RPLIDAR driver and laser filter',
        ),
        DeclareLaunchArgument(
            'ekf', default_value='true',
            description='Start the EKF; if false, the driver publishes odom -> base_footprint',
        ),
        create_driver,
        velocity_smoother,
        velocity_smoother_lifecycle,
        robot_state_publisher,
        bno085_driver,
        rplidar_driver,
        laser_filter,
        ekf,
    ])
