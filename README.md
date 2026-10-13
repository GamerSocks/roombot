# Roombot workspace

ROS 2 Lyrical workspace for Ubuntu 26.04. External source dependencies are
recorded in `dependencies.repos`, tracking each fork's `lyrical` branch.

## Layout

```text
dependencies.repos
src/
  roombot_bringup/
  external/
    create_robot_lyrical/
    bno08x_ros2_driver_lyrical/
```

The workspace repository tracks the dependency manifest and workspace files.
The external checkouts are separate Git repositories and are ignored here:

- [create_robot_lyrical](https://github.com/GamerSocks/create_robot_lyrical)
- [bno08x_ros2_driver_lyrical](https://github.com/GamerSocks/bno08x_ros2_driver_lyrical)

Changes to either driver belong in its source fork. Roombot packages live
directly under `src/` and are tracked by this workspace repository.

## Setup and build

Install ROS 2 Lyrical first, then install the workspace tools:

```bash
sudo apt update
sudo apt install python3-vcstool python3-rosdep python3-colcon-common-extensions
```

Clone the workspace, then import the latest source dependencies. `rosdep` must
already be initialized; run `rosdep update` if its dependency database needs
refreshing.

```bash
git clone https://github.com/GamerSocks/roombot.git
cd roombot
source /opt/ros/lyrical/setup.bash
mkdir -p src
vcs import src < dependencies.repos
rosdep install --from-paths src --ignore-src --rosdistro lyrical -y
colcon build --symlink-install
source install/setup.bash
```

Manifest paths are relative to `src/`. In a new terminal, source the ROS base
and this workspace's `install/setup.bash` before using its packages.

## Roomba 675 / Create 2

After building and sourcing the workspace, launch Roombot with:

```bash
ros2 run roombot_bringup roombot
```

This shortcut forwards any additional arguments to the launch command:

```bash
ros2 launch roombot_bringup roombot.launch.py
```

This starts the BNO085 IMU driver, RPLIDAR C1 driver, laser box filter and
Create 2 driver, and publishes the Create 2 robot description with its lidar.
Both sensors are enabled by default. Pass `imu:=false` to skip the IMU driver,
or `lidar:=false` to skip the lidar driver and laser filter. For example:

```bash
ros2 run roombot_bringup roombot imu:=false lidar:=false
```

The Create driver uses the Create 2 baud rate of 115200,
the serial device `/dev/serial/by-id/usb-FTDI_FT232R_USB_UART_BG03FSHI-if00-port0`,
and `oi_mode_workaround: true` for the Roomba 675's OI mode reporting workaround.
The serial path and workaround are configured in
`src/roombot_bringup/config/roomba_675.yaml`, which lists all Create driver
parameters. Model-derived axle length and wheel quantization variances are
shown as commented examples so the driver continues to calculate their defaults.

### Wheel balance

`wheel_balance` in `src/roombot_bringup/config/roomba_675.yaml` adjusts wheel
commands to compensate for consistent physical drift. It defaults to `0.0`
(no correction) and must be finite and strictly between -1 and 1.

For forward travel, positive values bias right to compensate for leftward
drift; negative values bias left to compensate for rightward drift.
For example, `0.02` multiplies the left wheel command by 1.02 and the right
by 0.98. The correction also applies to reverse motion and turns; zero wheel
commands stay zero. At the wheel speed limit, both corrected commands are
scaled together to preserve their ratio, reducing the requested overall speed.

Tune it while the driver is running, starting with small changes:

```bash
ros2 param set /create_driver wheel_balance 0.02
```

The new value applies to the next `cmd_vel` message. Save the chosen value in
the YAML file for subsequent launches. Runtime changes are not saved
automatically. Check straight travel in both directions at representative
speeds; this is a fixed correction, not an IMU heading controller.

Encoder-based odometry remains independent of this command correction.
Calibrate `left_wheel_distance_scale`, `right_wheel_distance_scale`, and
`odometry_axle_length` separately when calibrating measured motion.

## Python linting

Run `ruff check .` from the workspace root to lint new Python code.
Run `ruff check --show-files .` to see the selected files.
Install Ruff separately if it is not already available (for example, `pipx install ruff`).

`ruff.toml` explicitly opts in Python files written from scratch for this workspace,
starting with `src/roombot_bringup/launch/roombot.launch.py`.
Add each future Python file to `include` only if it was written from scratch;
do not add existing or vendored files.
External drivers and build outputs are excluded even when passed explicitly to Ruff.

The rules follow the [ROS 2 Python style guidance](https://github.com/ros2/ros2_documentation/blob/lyrical/source/The-ROS2-Project/Contributing/Code-Style-Language-Versions.rst):
PEP 8, single quotes where escaping is unnecessary, and one import per line.
The line limit is 99 characters to match [ament_flake8](https://github.com/ament/ament_lint/blob/lyrical/ament_flake8/ament_flake8/configuration/ament_flake8.ini).
Use hanging indents for continuation lines when writing code; Ruff's lint rules
do not enforce every ROS 2 layout convention and do not replace the ament checks.

## BNO085 over I2C

The BNO fork's `lyrical` branch starts from upstream `bnbhat/add-covariance` commit
`397b28fbdc323ef782f42865f1e88e9fe8649681`, which includes the timestamp fix and
configurable IMU covariances. It adds a Lyrical CMake compatibility fix using
exported ROS targets instead of `ament_target_dependencies`.

The Roombot launch file starts `bno08x_driver` using
`src/roombot_bringup/config/bno085_i2c.yaml`.
It uses `/dev/i2c-1` at address `0x4A`, publishes IMU data at 100 Hz with
frame ID `imu`, and disables magnetic-field publication.
Keep `i2c.address` quoted because the driver expects a string.
Rebuild after adding the config so it is available in the installed package.

To start only the IMU from the workspace root after sourcing the workspace:

```bash
ros2 run bno08x_driver bno08x_driver --ros-args \
  -r __node:=bno08x_driver \
  --params-file src/roombot_bringup/config/bno085_i2c.yaml
```

The executable's default node name is `bno08x_ros`.
The name remapping makes it match the config's `bno08x_driver` key;
the bringup launch file already sets this name.

The IMU covariance defaults are tunable starting values, not measurements of
this sensor. Hardware communication and IMU fusion have not been tested here.

## RPLIDAR C1 and laser filtering

Bringup uses the Lyrical `lgdx_rplidar_c1` driver with
`src/roombot_bringup/config/rplidar_c1.yaml`. It publishes raw scans on
`/scan_raw`; `laser_filters` publishes the resulting scans on `/scan`.
Configure SLAM to consume `/scan`.

The serial port uses the configured CP2102N adapter's stable
`/dev/serial/by-id/...` path, so it remains valid when `/dev/ttyUSB*` numbering
changes. The C1 uses 460800 baud and publishes scans in the `laser` frame.

`src/roombot_bringup/config/laser_filter.yaml` defines a box in the
`base_footprint` frame. Its min/max bounds, in metres, enclose an obstructing
robot part. Adjust them to match the hardware, allowing a small margin and
ensuring the Z bounds include the laser scan plane.
With `invert: false`, returns inside the box become `NaN`.

The Roombot Xacro includes the original Create 2 description and adds a
`laser` link attached to `base_footprint` by the fixed `laser_joint`, with
`xyz="-0.1028 0.0 0.1028"` metres and a yaw of pi radians. Verify this mounting
pose against the hardware before using SLAM. The separately mounted BNO085
uses the `imu` link, currently coincident and aligned with `base_footprint`
for angular velocity use. `robot_state_publisher` publishes both transforms.
Compare `/scan_raw` and `/scan` in RViz after configuring the box.
Rebuild after adding these configuration files so they are installed.

## Updating dependencies

New imports use the latest commit on each fork's `lyrical` branch. To update
existing checkouts, run from the workspace root:

```bash
vcs custom src/external --git --args pull --ff-only
source /opt/ros/lyrical/setup.bash
rosdep install --from-paths src --ignore-src --rosdistro lyrical -y
colcon build --symlink-install
source install/setup.bash
```

Both checkouts should stay on their `lyrical` branches. The pull command only
fast-forwards; resolve any local changes or diverged history before retrying.
Pulling the workspace repository or running a build alone does not update the
external repositories.

The bundled `libcreate` source updates with `create_robot_lyrical`. Changes in
the separate upstream `AutonomyLab/libcreate` repository must first be
incorporated into that fork.

Make, validate, commit, and push driver changes in the corresponding source
fork. No manifest change is needed for new commits on the tracked branches.
Branch tracking means fresh imports can use different revisions over time;
APT package versions installed by `rosdep` are also not locked.
