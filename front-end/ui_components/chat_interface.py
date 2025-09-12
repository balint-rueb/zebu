from nicegui import ui

class ChatInterface:
   def __init__(self):
        with ui.card().classes('w-full'):
             with ui.column().classes('w-full'):
                # A simple representation of a chat interface
                messages = ui.column().classes('w-full h-64 overflow-y-auto border-2 rounded-lg p-2 bg-gray-100')
                with ui.row().classes('w-full items-center'):
                    text_input = ui.input(placeholder='Ask a question...').classes('flex-grow')
                    send_button = ui.button('Send', on_click=lambda: (
                        ui.chat_message(text_input.value, sent=True).move(messages),
                        text_input.set_value('')
                    ))
                    send_button.props('icon=send')