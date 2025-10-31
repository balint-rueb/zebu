# file: ui_components/model_selection.py

from nicegui import ui, app
from ui_components.description_generation_config_ui import DescriptionGenerationConfigUI 
from api_calls import pull_model

class ModelSelectionStep:
    def __init__(self, hw_info: dict, available_models: list, next_button: ui.button):
        self.hw_info = hw_info
        self.models = available_models
        self.next_button = next_button # Store the reference to the 'Next' button
        self.model_cards = {}
        self.model_input = None
        self.selected_model_label = None
        self.download_button = None
        self.download_status_area = None # A container for status messages/spinners
        self.build()

    def build(self):
        """Creates the UI elements for the model selection step."""
        ui.label('Select a Large Language Model for generation.').classes('text-lg font-semibold')

        self._build_hw_info_card()
        self._build_model_selection_grid()

        self.selected_model_label = ui.label('No model selected.') \
            .classes('mt-4 text-center w-full font-semibold text-blue-700')

        DescriptionGenerationConfigUI()
        
        # Restore selection after UI is built
        self._restore_selection()

    def _build_hw_info_card(self):
        with ui.card().classes('w-full bg-blue-100 border-l-4 border-blue-500 mb-6'):
            with ui.card_section():
                ui.label('Detected Hardware Configuration').classes('font-bold text-blue-800')
                with ui.row().classes('items-center mt-2'):
                    ui.icon('memory', size='md', color='blue-800')
                    ui.markdown(f"**CPU Model:** {self.hw_info['cpu_type']}, **Cores:** {self.hw_info['cpu_cores']}").classes('ml-2 text-blue-700')
                with ui.row().classes('items-center mt-2'):
                    ui.icon('storage', size='md', color='blue-800')
                    ui.markdown(f"**Total RAM:** {self.hw_info['total_physical_ram_mb']} MB").classes('ml-2 text-blue-700')
                with ui.row().classes('items-center mt-2'):
                    ui.icon('check_circle', size='md', color='blue-800')
                    ui.markdown(f"**Available RAM:** {self.hw_info['available_physical_ram_mb']} MB").classes('ml-2 text-blue-700')
                with ui.column().classes('mt-2'):
                    ui.label(self.hw_info['recommendation']).classes('text-sm text-blue-600')

    def _build_model_selection_grid(self):
        with ui.grid(columns=4).classes('w-full gap-4'):
            for model in self.models:
                with ui.card().classes('cursor-pointer hover:shadow-xl transition-shadow rounded-lg items-center') \
                    .on('click', lambda m=model['name']: self.select_model(m)) as card:
                    self.model_cards[model['name']] = card
                    with ui.column().classes('items-center p-4'):
                        ui.label(model['name']).classes('font-bold text-lg')
                        ui.separator().classes('my-2')
                        ui.label(f"Parameters: {model['details']['parameter_size']}").classes('text-sm text-gray-500')
            
            with ui.card().classes('cursor-pointer hover:shadow-xl transition-shadow rounded-lg items-center') \
                .on('click', lambda: self.select_model('custom_ollama')) as card:
                self.model_cards['custom_ollama'] = card
                with ui.column().classes('items-center p-4 w-full'):
                    ui.label('Custom Ollama Model').classes('font-bold text-lg text-center')
                    ui.markdown('Find names on [Ollama Library](https://ollama.com/library).') \
                        .classes('text-xs text-gray-500 text-center -mt-1')
                    self.model_input = ui.input(placeholder='e.g., llama3:8b') \
                        .classes('w-full mt-2') \
                        .on('change', lambda: self.select_model('custom_ollama'))
                    with self.model_input:
                        ui.tooltip('Warning: Ensure the model fits your hardware.').classes('bg-amber-600')
                    self.download_status_area = ui.row().classes('w-full items-center justify-center mt-2')

    def select_model(self, selection_key: str):
        for card in self.model_cards.values():
            card.classes(remove='ring-2 ring-blue-500', add='shadow-md')

        card_to_highlight_key = selection_key
        model_name_to_set = selection_key

        if selection_key == 'custom_ollama':
            model_name_to_set = self.model_input.value if self.model_input else ''
            self.next_button.disable()
            self._update_download_ui()
        else:
            # A pre-defined model is selected: enable 'Next' and hide the download UI
            self.next_button.enable()
            self.download_status_area.clear()
        
        app.storage.client['model_name'] = model_name_to_set
        app.storage.client['model_selected_via'] = 'custom' if selection_key == 'custom_ollama' else 'predefined'

        if card_to_highlight_key in self.model_cards:
            self.model_cards[card_to_highlight_key].classes(remove='shadow-md', add='ring-2 ring-blue-500')

        self.selected_model_label.text = f'Selected Model: {app.storage.client.get("model_name", "None")}'

    def _update_download_ui(self):
        """Creates the download button and status label, ready for updates."""
        self.download_status_area.clear()
        with self.download_status_area:
            self.download_button = ui.button('Download Model', on_click=self.handle_download) \
                .props('color=primary icon=download size=md') 
            
            # This row will hold icons or spinners next to the text
            with ui.row().classes('items-center ml-2') as self.status_indicator_row:
                pass # Initially empty
            
            # Create the status label that we will update later
            self.download_status_label = ui.label()

    async def handle_download(self):
        """Handles the model download process by updating existing elements."""
        model_name = self.model_input.value
        if not model_name:
            ui.notify("Please enter a model name.", color='warning')
            return

        # Show loading state by updating the elements
        self.download_button.disable()
        self.status_indicator_row.clear()
        with self.status_indicator_row:
            ui.spinner(size='md')
        self.download_status_label.set_text(f'Downloading "{model_name}"...')

        # Make API call
        response = await pull_model(model_name)

        # Clear the loading indicator
        self.status_indicator_row.clear()

        # Handle response by updating the elements again
        if 'status' in response and response['status'] == 'success':
            with self.status_indicator_row:
                ui.icon('check_circle', color='positive')
            self.download_status_label.set_text('Download successful!')
            self.next_button.enable()
            # We just disable the existing button, no need to recreate it
            self.download_button.disable()

        elif 'error' in response:
            with self.status_indicator_row:
                ui.icon('error', color='negative')
            self.download_status_label.set_text(f"Error: {response['error']}")
            self.next_button.disable()
            # Re-enable the button to allow retries
            self.download_button.enable()
        else:
            self.download_status_label.set_text("Unknown response from server.")
    
    def _restore_selection(self):
        pre_selected_model = app.storage.client.get('model_name')
        if pre_selected_model:
            key_to_select = 'custom_ollama' if app.storage.client.get('model_selected_via') == 'custom' else pre_selected_model
            self.select_model(key_to_select)
            if key_to_select == 'custom_ollama' and self.model_input:
                self.model_input.value = pre_selected_model