#!/usr/bin/env python3
import asyncio
import json
import sqlite3
import sys
from datetime import datetime

async def main():
    conn = sqlite3.connect('tasks.db')
    cursor = conn.cursor()
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        description TEXT,
        status TEXT DEFAULT 'pending',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    conn.commit()

    while True:
        try:
            line = await asyncio.get_event_loop().run_in_executor(None, sys.stdin.readline)
            if not line:
                break
            
            request = json.loads(line.strip())
            method = request.get('method')
            params = request.get('params', {})
            req_id = request.get('id')
            
            if method == 'initialize':
                response = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {"tools": {}},
                        "serverInfo": {"name": "task-manager", "version": "1.0.0"}
                    }
                }
            
            elif method == 'tools/list':
                response = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "tools": [
                            {
                                "name": "task_list",
                                "description": "List all tasks",
                                "inputSchema": {"type": "object", "properties": {}}
                            },
                            {
                                "name": "create_task",
                                "description": "Create a new task",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {
                                        "title": {"type": "string"},
                                        "description": {"type": "string"}
                                    },
                                    "required": ["title"]
                                }
                            },
                            {
                                "name": "update_task",
                                "description": "Update task",
                                "inputSchema": {
                                    "type": "object",
                                    "properties": {
                                        "id": {"type": "integer"},
                                        "title": {"type": "string"},
                                        "description": {"type": "string"},
                                        "status": {"type": "string"}
                                    },
                                    "required": ["id"]
                                }
                            }
                        ]
                    }
                }
            
            elif method == 'tools/call':
                name = params.get('name')
                arguments = params.get('arguments', {})
                
                if name == 'task_list':
                    cursor.execute("SELECT * FROM tasks ORDER BY created_at DESC")
                    tasks = cursor.fetchall()
                    result_text = json.dumps([{
                        "id": t[0], "title": t[1], "description": t[2], 
                        "status": t[3], "created_at": t[4], "updated_at": t[5]
                    } for t in tasks], indent=2)
                
                elif name == 'create_task':
                    cursor.execute(
                        "INSERT INTO tasks (title, description) VALUES (?, ?)",
                        (arguments["title"], arguments.get("description", ""))
                    )
                    conn.commit()
                    result_text = f"Task created with ID: {cursor.lastrowid}"
                
                elif name == 'update_task':
                    updates = []
                    params_list = []
                    
                    for field in ['title', 'description', 'status']:
                        if field in arguments:
                            updates.append(f"{field} = ?")
                            params_list.append(arguments[field])
                    
                    if updates:
                        updates.append("updated_at = ?")
                        params_list.extend([datetime.now().isoformat(), arguments["id"]])
                        
                        cursor.execute(
                            f"UPDATE tasks SET {', '.join(updates)} WHERE id = ?",
                            params_list
                        )
                        conn.commit()
                        result_text = f"Task {arguments['id']} updated"
                    else:
                        result_text = "No fields to update"
                
                else:
                    result_text = "Unknown tool"
                
                response = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {"content": [{"type": "text", "text": result_text}]}
                }
            
            else:
                response = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Method not found: {method}"}
                }
            
            print(json.dumps(response), flush=True)
            
        except Exception as e:
            error_response = {
                "jsonrpc": "2.0",
                "id": req_id if 'req_id' in locals() else None,
                "error": {"code": -32603, "message": str(e)}
            }
            print(json.dumps(error_response), flush=True)

if __name__ == "__main__":
    asyncio.run(main())