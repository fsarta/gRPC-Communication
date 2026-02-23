# 🎛️ Axis Control Panel
### PLCopen Motion Control Web Interface (gRPC)

> **Yaskawa Italia Srl** > *© Copyright Yaskawa Italia Srl All Rights Reserved*

---

### 🛠️ Technical Specifications

| Parameter | Value |
| :--- | :--- |
| **Application** | Axis Control Panel |
| **Engineering** | iCube Engineer 2026.0 |
| **Hardware Req.** | iC9226M-EC / iC9226M-FSoE |
| **Tested with** | - |
| **Functionality** | Axis Control Panel (PLCopen Part 1) |

### 📅 Change Log

| Version | Date | Expert in Charge | Changes Applied |
| :---: | :---: | :--- | :--- |
| **0.0.9** | 16-02-2026 | **F. Sarta** (Francesco.Sarta@yaskawa.eu) | 🔧 Fixed Velocity and Torque |
| **0.0.8** | 06-02-2026 | **F. Sarta** (Francesco.Sarta@yaskawa.eu) | 🔧 Optimised GUI v2 |
| **0.0.7** | 06-02-2026 | **F. Sarta** (Francesco.Sarta@yaskawa.eu) | 🔧 Optimised GUI |
| **0.0.6** | 06-02-2026 | **F. Sarta** (Francesco.Sarta@yaskawa.eu) | 🔧 Cached memory system implemented |
| **0.0.4** | 05-02-2026 | **F. Sarta** (Francesco.Sarta@yaskawa.eu) | 🔧 Optimised GUI and responsiveness |
| **0.0.3** | 05-02-2026 | **F. Sarta** (Francesco.Sarta@yaskawa.eu) | 🔧 Implemented choice instance axis |
| **0.0.2** | 04-02-2026 | **F. Sarta** (Francesco.Sarta@yaskawa.eu) | 🔧 Modified ‘start.sh’ permissions |
| **0.0.1** | 04-02-2026 | **F. Sarta** (Francesco.Sarta@yaskawa.eu) | ✨ New Version Released |

---

## 📖 Overview
This application provides a modern, web-based HMI to control motion axes on **Yaskawa iCube controllers**. It utilizes **gRPC** for high-speed communication and fully supports **PLCopen Part 1** standards.

The application is designed to be **completely offline-capable** and **self-installing**. It includes a self-repair mechanism that automatically handles Python library dependencies and Linux binary compatibility issues on the PLCnext firmware.

## 🚀 Key Features
* **Web-Based HMI:** Control axes directly from any browser (Desktop/Mobile).
* **PLCopen Support:** Native support for standard function blocks including `MC_MoveAbsolute`, `MC_MoveVelocity`, `MC_Stop`, and synchronization blocks (Gear/Cam).
* **Real-time Monitoring:** Live feedback for Position, Velocity, Torque, Errors, and Status flags.
* **Zero-Config Deployment:** Includes all required Python libraries (Flask, gRPC, Protobuf). No internet connection required on the PLC.

## 📋 Prerequisites

| Component | Requirement |
| :--- | :--- |
| **Hardware** | iC9226M-EC / iC9226M-FSoE (or compatible PLCnext controller) |
| **Firmware** | 2026.0.0 or higher |
| **Software** | iCube Engineer 2026.0 (for IEC 61131-3 logic) |

---

## ⚙️ PLC Configuration (iCube Engineer)

To enable communication between the Web Interface and the Controller, you must define the specific data structures in your **iCube Engineer** project.

### 1. Create User Data Types (DUT)
Copy the following code into a generic **DUT (Data Unit Type)** file (e.g., named `HMI_Motion_Interface`). This defines the structures for commands, status, and parameters.

```pascal
// -----------------------------------------------------------------------------
// Data Structures for HMI Motion Control Interface (PLCopen Part 1)
// -----------------------------------------------------------------------------

TYPE ST_MC_Power :
STRUCT
    // Inputs
    Enable : BOOL;
    EnablePositive : BOOL;
    EnableNegative : BOOL;
    // Outputs
    Status : BOOL;
    Busy : BOOL;
    Active : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_Reset :
STRUCT
    // Inputs
    Execute : BOOL;
    // Outputs
    Done : BOOL;
    Busy : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_Home :
STRUCT
    // Inputs
    Execute : BOOL;
    Position : LREAL;
    HomingMode : INT;
    BufferMode : INT;
    // Outputs
    Done : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_Stop :
STRUCT
    // Inputs
    Execute : BOOL;
    Deceleration : LREAL;
    Jerk : LREAL;
    // Outputs
    Done : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_Halt :
STRUCT
    // Inputs
    Execute : BOOL;
    Deceleration : LREAL;
    Jerk : LREAL;
    BufferMode : INT;
    // Outputs
    Done : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_MoveAbsolute :
STRUCT
    // Inputs
    Execute : BOOL;
    Position : LREAL;
    Velocity : LREAL;
    Acceleration : LREAL;
    Deceleration : LREAL;
    Jerk : LREAL;
    Direction : INT;
    BufferMode : INT;
    // Outputs
    Done : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_MoveRelative :
STRUCT
    // Inputs
    Execute : BOOL;
    Distance : LREAL;
    Velocity : LREAL;
    Acceleration : LREAL;
    Deceleration : LREAL;
    Jerk : LREAL;
    BufferMode : INT;
    // Outputs
    Done : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_MoveAdditive :
STRUCT
    // Inputs
    Execute : BOOL;
    Distance : LREAL;
    Velocity : LREAL;
    Acceleration : LREAL;
    Deceleration : LREAL;
    Jerk : LREAL;
    BufferMode : INT;
    // Outputs
    Done : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_MoveVelocity :
STRUCT
    // Inputs
    Execute : BOOL;
    Velocity : LREAL;
    Acceleration : LREAL;
    Deceleration : LREAL;
    Jerk : LREAL;
    Direction : INT;
    BufferMode : INT;
    // Outputs
    InVelocity : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_TorqueControl :
STRUCT
    // Inputs
    Execute : BOOL;
    Torque : LREAL;
    TorqueRamp : LREAL;
    Velocity : LREAL;
    Acceleration : LREAL;
    Deceleration : LREAL;
    Jerk : LREAL;
    BufferMode : INT;
    // Outputs
    InTorque : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_SetPosition :
STRUCT
    // Inputs
    Execute : BOOL;
    Position : LREAL;
    Relative : BOOL;
    // Outputs
    Done : BOOL;
    Busy : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

// --- Synchronization (Gear / Cam) ---

TYPE ST_MC_GearIn :
STRUCT
    Execute : BOOL;
    RatioNumerator : LREAL;
    RatioDenominator : LREAL;
    Acceleration : LREAL;
    Deceleration : LREAL;
    Jerk : LREAL;
    BufferMode : INT;
    // Outputs
    InGear : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_GearInPos :
STRUCT
    Execute : BOOL;
    RatioNumerator : LREAL;
    RatioDenominator : LREAL;
    MasterSyncPosition : LREAL;
    SlaveSyncPosition : LREAL;
    SyncMode : INT;
    Velocity : LREAL;
    Acceleration : LREAL;
    Deceleration : LREAL;
    Jerk : LREAL;
    BufferMode : INT;
    // Outputs
    InGear : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_GearOut :
STRUCT
    Execute : BOOL;
    // Outputs
    Done : BOOL;
    Busy : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_CamIn :
STRUCT
    Execute : BOOL;
    MasterOffset : LREAL;
    SlaveOffset : LREAL;
    MasterScaling : LREAL;
    SlaveScaling : LREAL;
    StartMode : INT;
    Velocity : LREAL;
    Acceleration : LREAL;
    Deceleration : LREAL;
    Jerk : LREAL;
    BufferMode : INT;
    // Outputs
    InSync : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
    EndOfProfile : BOOL;
END_STRUCT
END_TYPE

TYPE ST_MC_CamInPos :
STRUCT
    Execute : BOOL;
    MasterOffset : LREAL;
    SlaveOffset : LREAL;
    MasterScaling : LREAL;
    SlaveScaling : LREAL;
    MasterSyncPosition : LREAL;
    SlaveSyncPosition : LREAL;
    StartMode : INT;
    Velocity : LREAL;
    Acceleration : LREAL;
    Deceleration : LREAL;
    Jerk : LREAL;
    BufferMode : INT;
    // Outputs
    InSync : BOOL;
    Busy : BOOL;
    Active : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
    EndOfProfile : BOOL;
END_STRUCT
END_TYPE

TYPE ST_MC_CamOut :
STRUCT
    Execute : BOOL;
    // Outputs
    Done : BOOL;
    Busy : BOOL;
    CommandAborted : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

// --- Status & Reading ---

TYPE ST_MC_ReadActualPosition :
STRUCT
    Enable : BOOL;
    Valid : BOOL;
    Error : BOOL;
    ErrorID : WORD;
    Position : LREAL;
END_STRUCT
END_TYPE

TYPE ST_MC_ReadActualVelocity :
STRUCT
    Enable : BOOL;
    Valid : BOOL;
    Error : BOOL;
    ErrorID : WORD;
    Velocity : LREAL;
END_STRUCT
END_TYPE

TYPE ST_MC_ReadActualTorque :
STRUCT
    Enable : BOOL;
    Valid : BOOL;
    Error : BOOL;
    ErrorID : WORD;
    Torque : LREAL;
END_STRUCT
END_TYPE

TYPE ST_MC_ReadStatus :
STRUCT
    Enable : BOOL;
    // Outputs
    Valid : BOOL;
    Error : BOOL;
    ErrorID : WORD;
    Ready : BOOL;
    Warning : BOOL;
    ErrorStop : BOOL;
    Disabled : BOOL;
    Stopping : BOOL;
    Homing : BOOL;
    Standstill : BOOL;
    DiscreteMotion : BOOL;
    ContinuousMotion : BOOL;
    SynchronizedMotion : BOOL;
END_STRUCT
END_TYPE

TYPE ST_MC_ReadMotionState :
STRUCT
    Enable : BOOL;
    // Outputs
    Valid : BOOL;
    Error : BOOL;
    ErrorID : WORD;
    ConstantVelocity : BOOL;
    Accelerating : BOOL;
    Decelerating : BOOL;
    DirectionPositive : BOOL;
    DirectionNegative : BOOL;
END_STRUCT
END_TYPE

TYPE ST_MC_ReadAxisError :
STRUCT
    Enable : BOOL;
    // Outputs
    Valid : BOOL;
    Error : BOOL;
    ErrorID : WORD;
    AxisErrorID : WORD;
END_STRUCT
END_TYPE

TYPE ST_MC_ReadParameter :
STRUCT
    Enable : BOOL;
    ParameterNumber : DINT;
    // Outputs
    Valid : BOOL;
    Busy : BOOL;
    Error : BOOL;
    ErrorID : WORD;
    Value : LREAL;
END_STRUCT
END_TYPE

TYPE ST_MC_WriteParameter :
STRUCT
    Execute : BOOL;
    ParameterNumber : DINT;
    Value : LREAL;
    // Outputs
    Done : BOOL;
    Busy : BOOL;
    Error : BOOL;
    ErrorID : WORD;
END_STRUCT
END_TYPE

// -----------------------------------------------------------------------------
// Main Structure to instantiate as global variable or in Main
// Example: AxisControl : ST_AxisControl_Interface;
// -----------------------------------------------------------------------------

TYPE ST_AxisControl_Interface :
STRUCT
    // Basic Control
    MC_Power : ST_MC_Power;
    MC_Reset : ST_MC_Reset;
    MC_Home : ST_MC_Home;
    MC_Stop : ST_MC_Stop;
    MC_Halt : ST_MC_Halt;
    
    // Point-to-Point Movements
    MC_MoveAbsolute : ST_MC_MoveAbsolute;
    MC_MoveRelative : ST_MC_MoveRelative;
    MC_MoveAdditive : ST_MC_MoveAdditive;
    MC_MoveVelocity : ST_MC_MoveVelocity;
    MC_TorqueControl : ST_MC_TorqueControl;
    MC_SetPosition : ST_MC_SetPosition;
    
    // Synchronization (Master/Slave)
    MC_GearIn : ST_MC_GearIn;
    MC_GearInPos : ST_MC_GearInPos;
    MC_GearOut : ST_MC_GearOut;
    MC_CamIn : ST_MC_CamIn;
    MC_CamInPos : ST_MC_CamInPos;
    MC_CamOut : ST_MC_CamOut;
    
    // Diagnostics and Parameters
    MC_ReadActualPosition : ST_MC_ReadActualPosition;
    MC_ReadActualVelocity : ST_MC_ReadActualVelocity;
    MC_ReadActualTorque : ST_MC_ReadActualTorque;
    MC_ReadStatus : ST_MC_ReadStatus;
    MC_ReadMotionState : ST_MC_ReadMotionState;
    MC_ReadAxisError : ST_MC_ReadAxisError;
    MC_ReadParameter : ST_MC_ReadParameter;
    MC_WriteParameter : ST_MC_WriteParameter;
END_STRUCT
END_TYPE