# Roombot workspace

ROS 2 Lyrical workspace for Ubuntu 26.04. External source dependencies are
recorded in `dependencies.repos` using full Git commit hashes.

## Layout

```text
dependencies.repos
src/
  external/
    create_robot_lyrical/
    bno08x_ros2_driver_lyrical/
```

The workspace repository tracks the dependency manifest and workspace files.
The external checkouts are separate Git repositories and are ignored here:

- [create_robot_lyrical](https://github.com/GamerSocks/create_robot_lyrical)
- [bno08x_ros2_driver_lyrical](https://github.com/GamerSocks/bno08x_ros2_driver_lyrical)

Changes to either driver belong in its source fork. Future Roombot packages can
live directly under `src/` and be tracked by this workspace repository.

## Setup and build

Install ROS 2 Lyrical first, then install the workspace tools:

```bash
sudo apt update
sudo apt install python3-vcstool python3-rosdep python3-colcon-common-extensions
```

Clone the workspace, then import the pinned source dependencies. `rosdep` must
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

## BNO085 over I2C

The BNO fork's `lyrical` branch starts from upstream `bnbhat/add-covariance` commit
`397b28fbdc323ef782f42865f1e88e9fe8649681`, which includes the timestamp fix and
configurable IMU covariances. It adds a Lyrical CMake compatibility fix using
exported ROS targets instead of `ament_target_dependencies`.

The ROS package is named `bno08x_driver`. Its I2C configuration is in
`src/external/bno08x_ros2_driver_lyrical/config/bno085_i2c.yaml`.
Adjust `i2c.bus` (default `/dev/i2c-7`) and `i2c.address` (default `0x4A`) to
match the connected hardware before launching the driver. Rebuild after
changing configuration so the installed configuration is current.

The IMU covariance defaults are tunable starting values, not measurements of
this sensor. Hardware communication and IMU fusion have not been tested here.

## Updating a dependency

1. Make, validate, commit, and push the change in the corresponding source fork.
2. Update that dependency's `version` in `dependencies.repos` to the full commit
   hash that was pushed. Keep the local dependency checkout at that commit.
3. Install any changed dependencies with `rosdep`, rebuild, and validate the
   workspace before committing the manifest update here.

Update pins deliberately; a branch moving upstream does not change this
workspace's recorded dependencies. The manifest pins Git source revisions,
but does not lock APT package versions installed by `rosdep`.
