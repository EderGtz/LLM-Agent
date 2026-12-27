from google.genai import types

from functions.paths import resolve_inside

def write_file(working_directory, file_path, content):

    path_to_file = resolve_inside(working_directory, file_path)

    if path_to_file is None:
        return f'Error: Cannot write to "{file_path}" as it is outside the permitted working directory'
    
    try:
        with open(path_to_file, "w") as f:
            f.write(content)
    except Exception as e:
        return f"Error: {e}"
    
    return f'Successfully wrote to "{file_path}" ({len(content)} characters written)'

schema_write_file = types.FunctionDeclaration(
    name = "write_file",
    description="Writes over a file in the specified path, constrained to the working directory. If the file does not exist, it is created. Returns the number of characters written",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="The path of the file to be written, relative to the working directory.",
            ),
            "content": types.Schema(
                type=types.Type.STRING,
                description="The content to write to the file"
            ),
        },
        required=["file_path", "content"]
    ), 
)
#write_file({'file_path': 'main.txt', 'content': 'hello'})
