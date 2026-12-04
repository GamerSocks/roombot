# Roombot

Roombot turns an iRobot Roomba 675 into an autonomous mapping robot built on
**ROS 2 Lyrical**. A Raspberry Pi 5 on top runs the whole stack on board:

- **SLAM**: builds a 2D lidar map of its surroundings with slam_toolbox, and saves
  and continues maps across sessions.
- **Autonomous navigation**: Nav2 plans collision-free paths with the robot's real
  footprint and follows them with the MPPI controller, backing out of tight spots
  when needed.
- **Frontier exploration**: explore_lite drives the robot to the edges of the known
  map until the whole area is mapped, then returns to the start pose.
- **Sensor fusion**: calibrated wheel odometry and IMU yaw rate are fused in an EKF.
- **Lightweight**: everything runs on the Pi; another machine is only needed for
  RViz.

![Roombot: a Roomba 675 with lidar and Raspberry Pi 5 on top](docs/images/roombot.jpg)

---

## Hardware

### Parts list

| # | Part | Qty | Notes |
| --- | --- | --- | --- |
| 1 | iRobot Roomba 675 | 1 | The model Roombot is tested and tuned with; see [Other Roomba models](#other-roomba-models) |
| 2 | Raspberry Pi 5, 8 GB | 1 | Runs Ubuntu 26.04 and the whole ROS 2 stack |
| 3 | microSD card | 1 | For the Pi's operating system and saved maps |
| 4 | Slamtec RPLIDAR C1 with UART adapter | 1 | 360° 2D lidar, up to 12 m range |
| 5 | BNO085 IMU breakout board (I2C) | 1 | Connected to the Pi's GPIO header (`/dev/i2c-1`, address `0x4A`) |
| 6 | USB to TTL serial adapter, FTDI FT232R, **5 V logic** | 1 | For the Roomba's serial port; see [Roomba serial cable](#roomba-serial-cable) |
| 7 | 7-pin Mini-DIN male plug or cable | 1 | Fits the Roomba's serial port; soldered to the FT232R adapter |
| 8 | USB Wi-Fi adapter | 1 | Network link for the Pi |
| 9 | USB power bank | 1 | Powers the Pi and the USB hub[^power] |
| 10 | Powered USB hub with external power input | 1 | Fed from the power bank; supplies the USB devices[^power] |

[^power]: The Pi 5 expects a 5 V / 5 A USB-C supply. With a supply that does not
    deliver 5 A, as with most power banks, the Pi limits the total current on its
    USB ports to 600 mA. The externally powered hub takes most of the USB load off
    the Pi, but the current surge of the lidar motor spinning up, together with the
    USB Wi-Fi adapter, can still exceed the budget and reset all USB ports.
    Workaround: keep the Wi-Fi adapter switched off until the lidar is spinning,
    then switch it back on.

### Other Roomba models

Roombot is **tested and tuned with the Roomba 675**: the odometry calibration,
the footprint and the driver settings in
`src/roombot_bringup/config/roomba_675.yaml` (for example the OI mode
workaround) all come from this robot. The
[Create driver](https://github.com/GamerSocks/create_robot_lyrical#supported-robots)
lists these models:

| Model | Driver support |
| --- | --- |
| iRobot Create 2 (firmware ≥ 3.2.6), Create 1, Roomba 400 series | Yes |
| Roomba 700 and 800 series | Yes, verified by third parties |
| Roomba 500 and 600 series | Yes, but not verified upstream (the 675 works here) |
| Roomba 900 series, original Roomba | No |

Other models need their own odometry calibration, footprint and driver
settings. The serial cable below follows the Roomba 600 / Create 2 Open
Interface; Create 1 and the Roomba 400 series use 57600 baud instead of 115200.

### Roomba serial cable

The Roomba's serial port is a 7-pin Mini-DIN socket at the rear right of the robot,
under a snap-off plastic cover. It uses **TTL serial at 0–5 V**, 115200 baud, 8 data
bits, no parity, 1 stop bit, no flow control
([iRobot Create 2 Open Interface Specification](https://cdn-shop.adafruit.com/datasheets/create_2_Open_Interface_Spec.pdf),
based on the Roomba 600 series). A plain RS-232 port won't work, and 3.3 V-only
adapters are not rated for the Roomba's 5 V output.

Unless you have a ready-made USB cable for the Roomba (iRobot sold one for the
Create 2), build one: solder a 7-pin Mini-DIN plug to an FT232R adapter set to
5 V.

| Mini-DIN pin | Roomba signal | FT232R adapter pin |
| --- | --- | --- |
| 3 | RXD (serial input to Roomba) | TX |
| 4 | TXD (serial output from Roomba) | RX |
| 6 or 7 | GND | GND |
| 1, 2 | Vpwr (unregulated battery voltage) | **Leave unconnected** |
| 5 | BRC (baud rate change) | Not needed |

The pin numbers follow the spec's diagram, which shows the socket on the robot.
The plug mirrors it, so check each pin before soldering. Pins 1 and 2 carry raw
battery voltage through a 200 mA fuse and must never touch the adapter's 5 V
pin.

---

## Software stack

```mermaid
flowchart LR
    lidar[RPLIDAR C1] --> filter[laser_filters] -->|/scan| slam[slam_toolbox]
    imu[BNO085] --> ekf[robot_localization EKF]
    create[Roomba driver] -->|wheel odometry| ekf
    ekf -->|odom → base_footprint| slam
    slam -->|/map, map → odom| nav2[Nav2]
    filter -->|/scan| nav2
    nav2 -->|/cmd_vel| smoother[velocity smoother]
    smoother -->|/cmd_vel_smoothed| create
```

| Component | Package | What it does |
| --- | --- | --- |
| Roomba driver | `create_driver` ([fork](https://github.com/GamerSocks/create_robot_lyrical)) | Drives the Roomba over its Open Interface, publishes wheel odometry |
| Lidar | `lgdx_rplidar_c1`, `laser_filters` | Publishes scans; a box filter removes returns from the robot's own parts |
| IMU | `bno08x_driver` ([fork](https://github.com/GamerSocks/bno08x_ros2_driver_lyrical)) | Publishes IMU data at 100 Hz |
| Robot model | `robot_state_publisher` | Create 2 description plus lidar and IMU frames |
| Odometry fusion | `robot_localization` | EKF fusing wheel odometry and IMU yaw rate |
| SLAM | `slam_toolbox` | Online asynchronous mapping |
| Planner | Nav2 Smac lattice | Plans with the full, non-circular footprint, including short reverse segments |
| Controller | Nav2 MPPI (default) or Regulated Pure Pursuit | Follows the path at up to 0.3 m/s and 0.7 rad/s |
| Velocity smoother | `nav2_velocity_smoother` | Limits acceleration before commands reach the driver |
| Exploration | `explore_lite` ([m-explore-ros2](https://github.com/robo-friends/m-explore-ros2)) | Sends Nav2 goals to frontiers in the slam_toolbox map; started separately |

Everything is started by two launch files in `roombot_bringup`:

| Launch file | Starts | Arguments (default) |
| --- | --- | --- |
| `roombot.launch.py` | Hardware: drivers, robot model, EKF, velocity smoother | `imu`, `lidar`, `ekf` (all `true`; set `false` to skip one) |
| `navigation.launch.py` | slam_toolbox and Nav2 | `map:=<name>` (empty: fresh map), `start_pose:=x,y,yaw` (empty: the map's first pose), `controller:=mppi\|rpp` (`mppi`) |

```text
src/
  roombot_bringup/      launch files, configuration, URDF (this repository)
  external/             driver forks and m-explore-ros2, imported with vcs (dependencies.repos)
```

---

## Mapping session

![Mapping session in RViz: the map and costmap grow as the robot explores](docs/images/mapping_session.gif)

A typical session, after [installation](#installation):

1. **Start the robot** on the Pi:
   ```bash
   ros2 run roombot_bringup roombot
   ```
2. **Start mapping and navigation** in a second terminal on the Pi. Without a
   `map` argument a fresh map is started:
   ```bash
   ros2 launch roombot_bringup navigation.launch.py
   ```
3. **Open RViz on another machine** (same network and `ROS_DOMAIN_ID`), add the
   `/map` display and send goals with the **2D Goal Pose** tool. The map grows as
   the robot drives.
4. **Save the map** to continue it later. Maps live in `~/maps`:
   ```bash
   mkdir -p ~/maps
   ros2 service call /slam_toolbox/serialize_map slam_toolbox/srv/SerializePoseGraph \
     "{filename: $HOME/maps/my_home}"
   ```
5. **Continue the map** in a later session. The robot starts at the map's first
   pose, or at a given pose:
   ```bash
   ros2 launch roombot_bringup navigation.launch.py map:=my_home start_pose:=0.4,-0.7,1.0
   ```

Instead of sending goals by hand (step 3), let the robot **explore on its own**
in a third terminal on the Pi while navigation is running:

```bash
ros2 run explore_lite explore --ros-args \
  --params-file $(ros2 pkg prefix roombot_bringup)/share/roombot_bringup/config/explore.yaml
```

It stops once no frontiers are left and drives back to its start pose. Stop it
earlier with Ctrl+C, then cancel the current goal as shown below.

To stop a running goal, use **Cancel** in RViz's Nav2 panel or:

```bash
ros2 service call /navigate_to_pose/_action/cancel_goal action_msgs/srv/CancelGoal "{}"
```

---

## Installation

### Requirements

- Raspberry Pi 5 with **Ubuntu 26.04** and **ROS 2 Lyrical**
- Another machine with ROS 2 Lyrical and RViz for visualization (optional)

### Build the workspace

Install the workspace tools:

```bash
sudo apt update
sudo apt install python3-vcstool python3-rosdep python3-colcon-common-extensions
```

Clone the workspace, import the driver forks and m-explore-ros2 (explore_lite
has no Lyrical binary package) and install all other dependencies with `rosdep`
(run `sudo rosdep init` and `rosdep update` first if rosdep is new on this
machine):

```bash
git clone https://github.com/GamerSocks/roombot.git
cd roombot
source /opt/ros/lyrical/setup.bash
mkdir -p src
vcs import src < dependencies.repos
rosdep install --from-paths src --ignore-src --rosdistro lyrical -y
colcon build --symlink-install --packages-skip multirobot_map_merge
source install/setup.bash
```

m-explore-ros2 also contains `multirobot_map_merge`, which Roombot doesn't use and
which doesn't build on Lyrical, hence `--packages-skip`.

Source `install/setup.bash` in every new terminal and after every build.

### Adapt to your hardware

- **Serial ports**: the Roomba and lidar are addressed by their stable
  `/dev/serial/by-id/...` paths. Set yours in
  `src/roombot_bringup/config/roomba_675.yaml` and
  `src/roombot_bringup/config/rplidar_c1.yaml` (list them with
  `ls /dev/serial/by-id/`).
- **Lidar mounting**: the lidar pose is defined in
  `src/roombot_bringup/urdf/create_2_with_lidar.urdf.xacro`.
- **Footprint**: Nav2 does not read the URDF collision geometry; the footprint
  polygon is set in `src/roombot_bringup/config/nav2.yaml`.
- **Laser filter box**: the box in `src/roombot_bringup/config/laser_filter.yaml`
  removes lidar returns from parts of the robot itself (in `base_footprint`
  coordinates, metres). If your lidar sees a different part of your build, adapt
  the box so it encloses that part with a small margin; compare `/scan_raw` and
  `/scan` in RViz to check it.

With `--symlink-install`, edits to YAML files only need a restart of the launch
file, not a rebuild.

### Run

```bash
ros2 run roombot_bringup roombot                      # hardware
ros2 launch roombot_bringup navigation.launch.py      # SLAM and navigation
```

---

## License

BSD-3-Clause
