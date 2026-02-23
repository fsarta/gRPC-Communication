#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PLCopen Part 1 Motion Control Web Interface
Complete implementation with all function blocks, logging, and optimization
Enhanced with external JSON configuration files for function blocks and error codes
"""
import sys
import os
import shutil
import subprocess
import glob

# ==================== GESTIONE LIBRERIE ====================
app_dir = os.path.dirname(os.path.abspath(__file__))
source_libs = os.path.join(app_dir, 'pylibs')           
target_libs = '/opt/plcnext/user/data/grpc_libs_v1'     

def setup_libraries():
    """Copia le librerie e corregge il bug del nome cygrpc"""
    if not os.path.exists(target_libs):
        print(f"[SETUP] Primo avvio: Installazione librerie in {target_libs}...")
        try:
            # 1. Copia la cartella
            shutil.copytree(source_libs, target_libs)
            
            # 2. Ripara i permessi (chmod 755)
            subprocess.call(['chmod', '-R', '755', target_libs])
            
            # 3. FIX CRITICO: Rinomina cygrpc.cpython-XXX.so -> cygrpc.so
            cython_path = os.path.join(target_libs, 'grpc', '_cython')
            # Cerca qualsiasi file .so che inizi con cygrpc
            so_files = glob.glob(os.path.join(cython_path, "cygrpc*.so"))
            
            for f in so_files:
                filename = os.path.basename(f)
                if filename != "cygrpc.so":
                    new_name = os.path.join(cython_path, "cygrpc.so")
                    print(f"[SETUP] Rinomina file critico: {filename} -> cygrpc.so")
                    os.rename(f, new_name)
            
            print("[SETUP] Installazione completata con successo.")
            
        except Exception as e:
            print(f"[ERRORE] Setup fallito: {e}")
            return source_libs
            
    return target_libs

# Esegui setup
final_libs_path = target_libs
if os.path.exists(source_libs):
    final_libs_path = setup_libraries()

if final_libs_path not in sys.path:
    sys.path.insert(0, final_libs_path)

# ==================== FINE SETUP ====================

from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import logging
import signal
import time
import json
from datetime import datetime
from collections import deque
from threading import Lock
from grpc_client import GrpcClient

# Logging setup
log_dir = '/opt/plcnext/logs/grpc_webserver'
try:
    os.makedirs(log_dir, exist_ok=True)
except OSError:
    log_dir = '/tmp/grpc_webserver'
    os.makedirs(log_dir, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(log_dir, 'motion_control.log')),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

grpc_client = None

MOTION_LOG_MAX = int(os.getenv('MOTION_LOG_MAX', 1000))
motion_logs = deque(maxlen=MOTION_LOG_MAX)
logs_lock = Lock()

READ_CACHE_TTL_SEC = float(os.getenv('READ_CACHE_TTL_SEC', 0.25))
read_cache = {}
read_cache_lock = Lock()

last_fb_outputs = {}
last_outputs_lock = Lock()

LOG_EVENT_OUTPUTS = {
    'Done',
    'Error',
    'CommandAborted',
    'InVelocity',
    'InTorque',
    'InGear',
    'InSync',
    'EndOfProfile'
}

# Load configuration files
PLCOPEN_FUNCTION_BLOCKS = {}
ERROR_CODES = {}

def load_json_configs():
    """Load function blocks and error codes from JSON files"""
    global PLCOPEN_FUNCTION_BLOCKS, ERROR_CODES
    
    # Try to load function_blocks.json
    fb_paths = [
        './json_data/function_blocks.json',
        '/opt/plcnext/config/function_blocks.json',
        '/opt/plcnext/user/config/function_blocks.json',
        './function_blocks.json',
        '/home/claude/function_blocks.json'
    ]
    
    for fb_path in fb_paths:
        if os.path.exists(fb_path):
            try:
                with open(fb_path, 'r', encoding='utf-8') as f:
                    PLCOPEN_FUNCTION_BLOCKS = json.load(f)
                logger.info(f"Loaded function blocks from: {fb_path}")
                logger.info(f"Loaded {len(PLCOPEN_FUNCTION_BLOCKS)} function blocks")
                break
            except Exception as e:
                logger.error(f"Failed to load function blocks from {fb_path}: {e}")
    
    if not PLCOPEN_FUNCTION_BLOCKS:
        logger.error("No function_blocks.json found! Motion control will not work properly.")
    
    # Try to load error_codes.json with multiple encodings
    error_paths = [
        './json_data/error_codes.json',
        '/opt/plcnext/config/error_codes.json',
        '/opt/plcnext/user/config/error_codes.json',
        './error_codes.json',
        '/home/claude/error_codes.json'
    ]
    
    for error_path in error_paths:
        if os.path.exists(error_path):
            # Try multiple encodings for Windows compatibility
            for encoding in ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']:
                try:
                    with open(error_path, 'r', encoding=encoding) as f:
                        ERROR_CODES = json.load(f)
                    logger.info(f"Loaded error codes from: {error_path} (encoding: {encoding})")
                    logger.info(f"Loaded {len(ERROR_CODES)} error codes")
                    break
                except (UnicodeDecodeError, json.JSONDecodeError) as e:
                    if encoding == 'iso-8859-1':  # Last attempt
                        logger.error(f"Failed to load error codes from {error_path} with all encodings: {e}")
                    continue
            if ERROR_CODES:
                break
    
    if not ERROR_CODES:
        logger.warning("No error_codes.json found. Error descriptions will not be available.")
        ERROR_CODES = {"0": "No error"}

# ==================== GRPC CLIENT ====================

def init_grpc_client():
    """Initialize gRPC client"""
    global grpc_client
    try:
        # Default gRPC address for PLCnext
        grpc_address = os.getenv('GRPC_ADDRESS', 'unix:///run/plcnext/grpc.sock')
        grpc_client = GrpcClient(grpc_address)
        logger.info(f"gRPC client initialized successfully with address: {grpc_address}")
        return True
    except Exception as e:
        logger.error(f"Failed to initialize gRPC client: {e}", exc_info=True)
        return False

def graceful_shutdown(signum, frame):
    """Handle shutdown signals"""
    logger.info(f"Received signal {signum}, shutting down gracefully...")
    sys.exit(0)

signal.signal(signal.SIGINT, graceful_shutdown)
signal.signal(signal.SIGTERM, graceful_shutdown)

# ==================== HELPER FUNCTIONS ====================

def add_motion_log(axis, fb_name, event, params, instance='default'):
    """Add an entry to the motion log"""
    with logs_lock:
        motion_logs.append({
            'timestamp': datetime.now().isoformat(),
            'axis': axis,
            'function_block': fb_name,
            'instance': instance,
            'event': event,
            'parameters': params
        })

def _resolve_fb_prefix(data, fb_name):
    """
    Resolve the full variable prefix for accessing FB instance ports.
    Returns: (axis_label, fb_instance, fb_prefix)
    """
    struct_var = data.get('struct_variable', '').strip()
    axis_var = data.get('axis_variable', '').strip()

    if struct_var:
        axis_label = struct_var
        fb_instance = 'default'
        fb_prefix = f"{struct_var}.{fb_name}"
    elif axis_var:
        axis_label = axis_var
        fb_instance = 'default'
        fb_prefix = f"{axis_var}.{fb_name}"
    else:
        return (None, None, None)

    return (axis_label, fb_instance, fb_prefix)

def _log_output_events(axis_label, fb_name, fb_instance, outputs):
    """
    Log output events when they transition from False to True.
    This prevents spamming the log with repeated True values.
    """
    fb_key = (axis_label, fb_name, fb_instance)
    with last_outputs_lock:
        last_out = last_fb_outputs.get(fb_key, {})
        for output_name in LOG_EVENT_OUTPUTS:
            current_val = outputs.get(output_name)
            previous_val = last_out.get(output_name)
            if current_val is True and previous_val is not True:
                add_motion_log(
                    axis_label,
                    fb_name,
                    output_name,
                    {'value': current_val},
                    fb_instance
                )
        last_fb_outputs[fb_key] = dict(outputs)

# ==================== HEALTH CHECK ====================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Simple health check endpoint"""
    if grpc_client is None:
        return jsonify({"status": "initializing", "grpc": False}), 503
    return jsonify({"status": "ok", "grpc": True}), 200

# ==================== GET FUNCTION BLOCKS ====================

@app.route('/api/plcopen/function_blocks', methods=['GET'])
def get_function_blocks():
    """Return the list of available function blocks and their definitions"""
    try:
        return jsonify({
            "function_blocks": PLCOPEN_FUNCTION_BLOCKS,
            "success": True
        }), 200
    except Exception as e:
        logger.error(f"Error getting function blocks: {e}")
        return jsonify({"error": str(e), "success": False}), 500

# ==================== ERROR CODE LOOKUP ====================

@app.route('/api/plcopen/error_code/<error_code>', methods=['GET'])
def get_error_description(error_code):
    """Get the description for a specific error code"""
    try:
        description = ERROR_CODES.get(str(error_code), f"Unknown error code: {error_code}")
        return jsonify({
            "error_code": error_code,
            "description": description,
            "success": True
        }), 200
    except Exception as e:
        logger.error(f"Error looking up error code: {e}")
        return jsonify({"error": str(e), "success": False}), 500

# ==================== EMERGENCY STOP ====================

@app.route('/api/plcopen/emergency_stop', methods=['POST'])
def emergency_stop():
    """Execute MC_Stop for emergency stop"""
    if grpc_client is None:
        init_grpc_client()

    try:
        data = request.get_json(silent=True) or {}
        
        # Resolve the FB prefix
        axis_label, fb_instance, fb_prefix = _resolve_fb_prefix(data, 'MC_Stop')
        if not fb_prefix:
            return jsonify({"error": "Missing struct_variable or axis_variable", "success": False}), 400

        # Get deceleration value from request or use default
        deceleration = data.get('deceleration', 10000.0)  # High deceleration for emergency
        jerk = data.get('jerk', 0.0)

        # Write MC_Stop inputs
        success = True
        
        # Set Execute to True to trigger the stop
        result = grpc_client.write_single(f"{fb_prefix}.Execute", True, "BOOL")
        if not result:
            success = False
            logger.error(f"Failed to set MC_Stop.Execute")
        
        # Set Deceleration
        result = grpc_client.write_single(f"{fb_prefix}.Deceleration", deceleration, "LREAL")
        if not result:
            success = False
            logger.error(f"Failed to set MC_Stop.Deceleration")
        
        # Set Jerk
        result = grpc_client.write_single(f"{fb_prefix}.Jerk", jerk, "LREAL")
        if not result:
            success = False
            logger.error(f"Failed to set MC_Stop.Jerk")

        # Log the emergency stop
        add_motion_log(
            axis_label,
            'MC_Stop',
            'EMERGENCY_STOP',
            {'deceleration': deceleration, 'jerk': jerk},
            fb_instance
        )

        return jsonify({
            "function_block": "MC_Stop",
            "axis": axis_label,
            "emergency_stop": True,
            "success": success
        }), 200 if success else 500

    except Exception as e:
        logger.error(f"Error executing emergency stop: {e}", exc_info=True)
        return jsonify({"error": str(e), "success": False}), 500

# ==================== READ FUNCTION BLOCK ====================

@app.route('/api/plcopen/read_fb', methods=['POST'])
def read_function_block():
    """Read all inputs, outputs, and inouts of a function block instance"""
    if grpc_client is None:
        init_grpc_client()

    try:
        data = request.get_json(silent=True) or {}
        fb_name = data.get('function_block')

        if not fb_name:
            return jsonify({"error": "Missing function_block", "success": False}), 400

        if fb_name not in PLCOPEN_FUNCTION_BLOCKS:
            return jsonify({"error": f"Unknown function block: {fb_name}", "success": False}), 404

        axis_label, fb_instance, fb_prefix = _resolve_fb_prefix(data, fb_name)
        if not fb_prefix:
            return jsonify({"error": "Missing struct_variable or axis_variable", "success": False}), 400

        fb_def = PLCOPEN_FUNCTION_BLOCKS[fb_name]

        cache_key = (fb_prefix, fb_name)
        now = time.time()
        with read_cache_lock:
            cached = read_cache.get(cache_key)

        if cached and (now - cached['timestamp']) < READ_CACHE_TTL_SEC:
            response_data = dict(cached['response'])
            response_data['from_cache'] = True
            return jsonify(response_data), 200

        # Build list of variables to read
        port_names = []
        var_mapping = {}

        # Inputs
        for input_name in fb_def.get('inputs', {}).keys():
            port_name = f"{fb_prefix}.{input_name}"
            port_names.append(port_name)
            var_mapping[port_name] = ('inputs', input_name)

        # Outputs
        for output_name in fb_def.get('outputs', {}).keys():
            port_name = f"{fb_prefix}.{output_name}"
            port_names.append(port_name)
            var_mapping[port_name] = ('outputs', output_name)

        # Read all variables
        results = grpc_client.read_multiple(port_names)

        # Organize results
        fb_state = {
            'inputs': {},
            'outputs': {},
            'inouts': {}
        }

        for input_name in fb_def.get('inputs', {}).keys():
            fb_state['inputs'][input_name] = None
        for output_name in fb_def.get('outputs', {}).keys():
            fb_state['outputs'][output_name] = None
        for inout_name in fb_def.get('inout', {}).keys():
            fb_state['inouts'][inout_name] = None

        for result in results:
            port_name = result.get('port_name')
            if port_name in var_mapping:
                category, name = var_mapping[port_name]
                fb_state[category][name] = result.get('value')

        _log_output_events(axis_label, fb_name, fb_instance, fb_state['outputs'])

        # Get error description if there's an error
        error_id = fb_state['outputs'].get('ErrorID', 0)
        error_description = None
        if error_id and error_id != 0:
            error_description = ERROR_CODES.get(str(error_id), f"Unknown error code: {error_id}")

        response_data = {
            "function_block": fb_name,
            "instance": fb_instance,
            "axis": axis_label,
            "state": fb_state,
            "error_description": error_description,
            "success": True
        }

        with read_cache_lock:
            read_cache[cache_key] = {
                'timestamp': now,
                'response': response_data
            }

        return jsonify(response_data), 200

    except Exception as e:
        logger.error(f"Error reading function block: {e}", exc_info=True)
        return jsonify({"error": str(e), "success": False}), 500

@app.route('/api/plcopen/execute_fb', methods=['POST'])
def execute_function_block():
    """Execute a function block by setting its inputs"""
    if grpc_client is None:
        init_grpc_client()

    try:
        data = request.get_json(silent=True) or {}
        fb_name = data.get('function_block')
        inputs = data.get('inputs', {}) or {}

        if not fb_name:
            return jsonify({"error": "Missing function_block", "success": False}), 400

        if fb_name not in PLCOPEN_FUNCTION_BLOCKS:
            return jsonify({"error": f"Unknown function block: {fb_name}", "success": False}), 404

        axis_label, fb_instance, fb_prefix = _resolve_fb_prefix(data, fb_name)
        if not fb_prefix:
            return jsonify({"error": "Missing struct_variable or axis_variable", "success": False}), 400

        fb_def = PLCOPEN_FUNCTION_BLOCKS[fb_name]

        # Write all inputs
        success = True
        for input_name, input_value in inputs.items():
            if input_name in fb_def.get('inputs', {}):
                if input_value is None:
                    continue
                port_name = f"{fb_prefix}.{input_name}"
                input_type = fb_def['inputs'][input_name]['type']

                result = grpc_client.write_single(port_name, input_value, input_type)
                if not result:
                    success = False
                    logger.error(f"Failed to write {port_name} = {input_value}")

        # Log execution
        add_motion_log(axis_label, fb_name, 'Execute', inputs, fb_instance)

        return jsonify({
            "function_block": fb_name,
            "instance": fb_instance,
            "axis": axis_label,
            "inputs_written": inputs,
            "success": success
        }), 200 if success else 500

    except Exception as e:
        logger.error(f"Error executing function block: {e}", exc_info=True)
        return jsonify({"error": str(e), "success": False}), 500

@app.route('/api/plcopen/logs', methods=['GET'])
def get_motion_logs():
    """Get motion control logs"""
    try:
        # Get query parameters
        limit = request.args.get('limit', 100, type=int)
        axis_filter = request.args.get('axis', None)
        fb_filter = request.args.get('function_block', None)
        event_filter = request.args.get('event', None)
        instance_filter = request.args.get('instance', None)

        with logs_lock:
            logs = list(motion_logs)

        # Apply filters
        if axis_filter:
            logs = [log for log in logs if log.get('axis') == axis_filter]
        if fb_filter:
            logs = [log for log in logs if log.get('function_block') == fb_filter]
        if event_filter:
            logs = [log for log in logs if log.get('event') == event_filter]
        if instance_filter:
            logs = [log for log in logs if log.get('instance') == instance_filter]

        # Limit results
        logs = logs[-limit:]

        return jsonify({
            "logs": logs,
            "count": len(logs),
            "success": True
        }), 200
    except Exception as e:
        logger.error(f"Error getting logs: {e}")
        return jsonify({"error": str(e), "success": False}), 500

@app.route('/api/plcopen/clear_logs', methods=['POST'])
def clear_motion_logs():
    """Clear motion control logs"""
    try:
        with logs_lock:
            motion_logs.clear()

        logger.info("Motion logs cleared")
        return jsonify({"success": True, "message": "Logs cleared"}), 200
    except Exception as e:
        logger.error(f"Error clearing logs: {e}")
        return jsonify({"error": str(e), "success": False}), 500

@app.route('/api/v1/read', methods=['POST'])
def read_variable():
    """Read a single variable (generic endpoint)"""
    if grpc_client is None: 
        if not init_grpc_client():
            return jsonify({"error": "gRPC init failed", "success": False}), 500
    try:
        data = request.get_json(silent=True) or {}
        port_name = data.get('port_name')
        
        if not port_name:
            return jsonify({"error": "Missing port_name", "success": False}), 400
            
        result = grpc_client.read_single(port_name)
        
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Read error: {e}")
        return jsonify({"error": str(e), "success": False}), 500
    
@app.route('/api/v1/discover/axes', methods=['GET'])
def get_axes_list():
    if grpc_client is None: 
        if not init_grpc_client():
            return jsonify({"error": "gRPC init failed", "success": False}), 500
    try:
        # Chiama la funzione di scoperta nel client
        axes_list = grpc_client.discover_axes()
        
        return jsonify({
            "count": len(axes_list),
            "axes": axes_list,
            "success": True
        }), 200
    except Exception as e:
        return jsonify({"error": str(e), "success": False}), 500

@app.route('/api/v1/read/axis_controller_values', methods=['POST'])
def read_axis_controller_values():
    """
    Read axis values from AxisController using axis reference.
    The AxisController is a FB that reads/writes ST_AxisControl_Interface 
    using an AXIS_REF to select which axis to monitor.
    """
    if grpc_client is None: 
        if not init_grpc_client():
            return jsonify({"error": "gRPC init failed", "success": False}), 500
    
    try:
        data = request.get_json(silent=True) or {}
        axis_name = data.get('axis_name', '').strip()
        
        if not axis_name:
            return jsonify({"error": "Missing axis_name", "success": False}), 400
        
        # Define the variables to read from AxisController
        # These correspond to ST_AxisControl_Interface members
        variables_to_read = [
            'AxisController.MC_ReadActualPosition.Position',
            'AxisController.MC_ReadActualVelocity.Velocity', 
            'AxisController.MC_ReadActualTorque.Torque',
            'AxisController.MC_ReadAxisError.AxisErrorID'
        ]
        
        # Build the full variable paths
        port_names = [f"Arp.Plc.Eclr/Main1.{var}" for var in variables_to_read]
        
        # Read all variables at once
        results = grpc_client.read_multiple(port_names)
        
        # Organize results
        values = {
            'position': None,
            'velocity': None,
            'torque': None,
            'error_id': None
        }
        
        for result in results:
            port_name = result.get('port_name', '')
            value = result.get('value')
            
            if 'Position' in port_name:
                values['position'] = value
            elif 'ActualVelocity' in port_name:
                values['velocity'] = value
            elif 'ActualTorque' in port_name:
                values['torque'] = value
            elif 'AxisErrorID' in port_name:
                values['error_id'] = value
        
        return jsonify({
            "axis_name": axis_name,
            "values": values,
            "success": True
        }), 200
        
    except Exception as e:
        logger.error(f"Error reading axis controller values: {e}", exc_info=True)
        return jsonify({"error": str(e), "success": False}), 500

@app.route('/api/v1/copy/axis_ref', methods=['POST'])
def copy_axis_ref():
    """
    Copy the AXIS_REF structure from the selected axis to AXIS_CONTROLLER.
    This allows the AxisController FB to work with the selected axis.
    
    The AXIS_REF type is a complex STRUCT containing:
    - AxisNum: UINT
    - DriverType: Yt_DriverType (INT)
    - AmplifierModel: STRING
    - MotorModel: STRING
    - Status: Yt_AxisStatusStruct (STRUCT with multiple BOOL fields)
    
    This endpoint reads all fields from the source axis and writes them to AXIS_CONTROLLER.
    """
    if grpc_client is None:
        if not init_grpc_client():
            return jsonify({"error": "gRPC init failed", "success": False}), 500
    
    try:
        data = request.get_json(silent=True) or {}
        source_axis = data.get('source_axis', '').strip() or data.get('axis_name', '').strip()
        target_axis = data.get('target_axis', '').strip() or "Arp.Plc.Eclr/AXIS_CONTROLLER"
        
        if not source_axis:
            return jsonify({"error": "Missing axis_name", "success": False}), 400
                
        logger.info(f"Copying AXIS_REF from {source_axis} to {target_axis}")
        
        # Define all fields to copy from AXIS_REF structure
        fields_to_copy = [
            # Main AXIS_REF fields
            {'name': 'AxisNum', 'type': 'UINT'},
            {'name': 'DriverType', 'type': 'INT'},
            {'name': 'AmplifierModel', 'type': 'STRING'},
            {'name': 'MotorModel', 'type': 'STRING'},
            # Status structure fields
            {'name': 'Status.P_OT', 'type': 'BOOL'},
            {'name': 'Status.N_OT', 'type': 'BOOL'},
            {'name': 'Status.Touchprobe1', 'type': 'BOOL'},
            {'name': 'Status.Touchprobe2', 'type': 'BOOL'},
            {'name': 'Status.Homed', 'type': 'BOOL'},
            {'name': 'Status.Brake', 'type': 'BOOL'},
            {'name': 'Status.HBB', 'type': 'BOOL'},
            {'name': 'Status.Alarm', 'type': 'BOOL'},
            {'name': 'Status.Warning', 'type': 'BOOL'},
            {'name': 'Status.ServoOn', 'type': 'BOOL'},
            {'name': 'Status.PowerOn', 'type': 'BOOL'},
            {'name': 'Status.TargetReached', 'type': 'BOOL'}
        ]
        
        # Read all fields from source axis
        read_vars = [f"{source_axis}.{field['name']}" for field in fields_to_copy]
        read_results = grpc_client.read_multiple(read_vars)
        
        # Create a mapping of field name to value
        values = {}
        for result in read_results:
            port_name = result.get('port_name', '')
            value = result.get('value')
            # Extract just the field name from the full path
            for field in fields_to_copy:
                if port_name.endswith(field['name']):
                    values[field['name']] = value
                    break
        
        # Write all fields to target
        write_success = True
        fields_written = 0
        
        for field in fields_to_copy:
            field_name = field['name']
            field_type = field['type']
            
            if field_name in values:
                target_var = f"{target_axis}.{field_name}"
                value = values[field_name]
                
                result = grpc_client.write_single(target_var, value, field_type)
                
                if result:
                    fields_written += 1
                    logger.debug(f"Written {target_var} = {value}")
                else:
                    logger.warning(f"Failed to write {target_var}")
                    write_success = False
            else:
                logger.warning(f"Field {field_name} not found in read results")
                write_success = False
        
        if write_success and fields_written == len(fields_to_copy):
            logger.info(f"Successfully copied AXIS_REF from {source_axis} to {target_axis}")
            return jsonify({
                "source_axis": source_axis,
                "target_axis": target_axis,
                "fields_copied": fields_written,
                "success": True,
                "message": f"AXIS_REF copied successfully"
            }), 200
        else:
            logger.error(f"Partial copy: {fields_written}/{len(fields_to_copy)} fields written")
            return jsonify({
                "source_axis": source_axis,
                "target_axis": target_axis,
                "fields_copied": fields_written,
                "total_fields": len(fields_to_copy),
                "success": False,
                "error": "Not all fields could be copied"
            }), 500
            
    except Exception as e:
        logger.error(f"Error copying AXIS_REF: {e}", exc_info=True)
        return jsonify({"error": str(e), "success": False}), 500
    
# ==================== SERVE HTML ====================

@app.route('/')
def index():
    """Serve the main HTML interface"""
    return render_template('index.html')

# ==================== MAIN ====================

if __name__ == '__main__':
    logger.info("=" * 60)
    logger.info("Starting PLCopen Motion Control Webserver")
    logger.info("=" * 60)

    # Load JSON configuration files
    load_json_configs()

    if not init_grpc_client():
        logger.error("Failed to initialize gRPC client")

    port = int(os.getenv('WEBSERVER_PORT', 8080))
    logger.info(f"Starting HTTP server on port {port}")

    app.run(host='0.0.0.0', port=port, debug=False)