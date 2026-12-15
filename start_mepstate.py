{
  "format": "mepState",
  "version": "0.1",
  "name": "Zero_StartPattern",

  "trigger": {
    "type": "signal",
    "value": "signal_1"
  },

  "security": {
    "allow_network": False,
    "allow_shell": False,
    "allow_file_write": True,
    "output_folder": "mep_output"
  },

  "mini_execution_pattern": {
    "action": "create_tirxy_grid",
    "seed": 737,
    "width": 8,
    "height": 8,
    "symbols": [".", "+", "*", "#"]
  },

  "effect": {
    "state_change": "ready_to_active",
    "message": "Mini Execution Pattern wurde sicher ausgeführt."
  }
}