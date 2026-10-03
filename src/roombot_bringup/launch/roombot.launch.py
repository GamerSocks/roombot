from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import AnyLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    roomba_config = PathJoinSubstitution(
        [FindPackageShare('roombot_bringup'), 'config', 'roomba_675.yaml']
    )
    create_launch = PathJoinSubstitution(
        [FindPackageShare('create_bringup'), 'launch', 'create_2.launch']
    )

    create_driver = IncludeLaunchDescription(
        AnyLaunchDescriptionSource(create_launch),
        launch_arguments={'config': roomba_config}.items(),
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
    )

    return LaunchDescription([
        create_driver,
        bno085_driver,
    ])
