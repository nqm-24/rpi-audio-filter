# Raspberry Pi Adaptive Audio Filter and Alarm Detection

## 1. 项目简介

本项目运行在 64 位 Raspberry Pi 系统上，实现实时音频采集、低通滤波、自适应截止频率调整、频谱分析、语音/报警声类型识别，并通过图形界面显示原始信号、滤波后信号、频谱和报警提示。

主要功能：

* 实时麦克风音频采集
* 原始音频与滤波后音频波形显示
* 原始频谱与滤波后频谱显示
* 手动调节低通滤波截止频率
* 自动模式下根据频谱能量调整截止频率
* 识别人声与报警声
* 检测到报警声后显示全屏报警提示
* 可保存原始音频和滤波后音频为 WAV 文件

## 2. 硬件与系统要求

```text
Raspberry Pi 64-bit OS
CPU 架构：aarch64
树莓派需要有显示屏
树莓派需要进入桌面环境
需要麦克风输入设备
建议使用 USB 麦克风或支持树莓派的音频采集设备
```

检查系统架构：

```bash
uname -m
```

如果输出：

```text
aarch64
```

说明系统符合要求。

## 3. 第一次连接树莓派

### 3.1 电脑打开移动热点

Windows 电脑打开移动热点时建议：

```text
网络频段：2.4 GHz
安全方式：WPA2
关闭热点节能功能
热点名称尽量使用英文
密码尽量使用英文和数字
```

### 3.2 树莓派设置 WLAN Country

在树莓派终端执行：

```bash
sudo raspi-config
```

进入：

```text
Localisation Options -> WLAN Country
```

选择：

```text
CN China
```

然后连接电脑热点。

### 3.3 开启 SSH

继续执行：

```bash
sudo raspi-config
```

进入：

```text
Interface Options -> SSH -> Enable
```

### 3.4 查看树莓派 IP

在树莓派终端执行：

```bash
hostname -I
```

也可以在 Windows 移动热点的"已连接设备"里查看树莓派 IP。

### 3.5 电脑 SSH 连接树莓派

在 Windows PowerShell 或 CMD 中执行：

```bash
ssh pi@树莓派IP
```

示例：

```bash
ssh pi@192.168.137.107
```

注意：这里是 `ssh pi@IP`，不是 `sudo pi@IP`。

## 4. 从 GitHub 拉取项目并自动安装环境

连接树莓派后，执行：

```bash
sudo apt update
sudo apt install -y git
cd ~
git clone https://github.com/你的用户名/rpi-audio-filter.git
cd rpi-audio-filter
bash setup.sh
```

安装脚本会自动完成：

* 检查系统是否为 aarch64
* 安装系统依赖
* 使用项目中的 `third_party/Miniforge3-Linux-aarch64.sh` 安装 Miniforge3
* 创建 `audio_filter` conda 环境
* 安装 Python 依赖
* 安装 PyAudio
* 测试依赖是否可用

## 5. 运行程序

确保树莓派已经进入桌面环境，并且显示屏正常工作。

执行：

```bash
cd ~/rpi-audio-filter
bash run.sh
```

程序窗口会显示在树莓派本机屏幕上。

## 6. 常见问题

### 问题 1：no display name and no $DISPLAY environment variable

报错示例：

```text
_tkinter.TclError: no display name and no $DISPLAY environment variable
```

原因：程序是图形界面程序，当前终端没有指定显示屏。

解决：

```bash
export DISPLAY=:0
export XAUTHORITY=/home/pi/.Xauthority
bash run.sh
```

同时确保树莓派已经进入桌面系统。

### 问题 2：ModuleNotFoundError: No module named 'numpy'

原因：没有进入正确的 conda 环境，或者依赖没有安装完成。

解决：

```bash
cd ~/rpi-audio-filter
bash setup.sh
bash run.sh
```

### 问题 3：fatal error: portaudio.h: No such file or directory

原因：PyAudio 编译时缺少 PortAudio 开发文件。

解决：

```bash
sudo apt install -y portaudio19-dev
cd ~/rpi-audio-filter
bash setup.sh
```

### 问题 4：检查麦克风和声卡

执行：

```bash
arecord -l
aplay -l
```

如果没有录音设备，需要检查 USB 麦克风或音频采集设备是否正确连接。

### 问题 5：运行程序后没有声音输入

可以先测试录音：

```bash
arecord -D plughw:1,0 -f cd -d 5 test.wav
aplay test.wav
```

如果设备号不是 `1,0`，需要根据 `arecord -l` 的结果修改设备号。
