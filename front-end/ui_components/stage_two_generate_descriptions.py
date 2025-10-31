import json
from nicegui import ui, app
from typing import Callable, Dict
from api_calls import check_for_descr_run, generate_descriptions # We'll need a new API call

class StageTwo:
    def __init__(self, on_complete: Callable, on_back: Callable):
        self.on_complete = on_complete
        self.on_back = on_back
        
        # --- STATE MANAGEMENT ---
        self.runs: Dict[int, str] = {} # This will hold all our run data, e.g., {1: "description text"}
        self.selected_run_id: int | None = None

        # --- UI LAYOUT ---
        ui.label('Manage Description Runs').classes('text-lg font-semibold mb-2')
        ui.label('Fetch existing runs, generate new ones, and edit the results.').classes('text-sm text-gray-500')
        
        with ui.row().classes('w-full gap-2 mt-4'):
            ui.button('Fetch Existing Runs', on_click=self.fetch_and_display, icon='refresh')
            self.generate_button = ui.button('Generate New Run', on_click=self.generate_and_display, icon='add').props('color=primary')
            self.generate_button.disable()

        # This container will hold the dynamic UI for selecting, editing, and saving runs
        self.content_area = ui.column().classes('w-full min-h-[300px] mt-4 p-4 border rounded-lg')

        # Define navigation buttons before the first call to update_display
        with ui.row().classes('w-full justify-end gap-2 mt-4'):
            ui.button('Back', on_click=self.on_back, color='grey')
            self.confirm_button = ui.button('Confirm Selection & Continue', on_click=self.confirm_selection)
        
        self.update_display() # Initial render

    async def fetch_and_display(self):
        """Fetches existing runs from the backend."""
        descr_config_id = app.storage.client.get('description_generation_config_id')
        if descr_config_id is None:
            ui.notify('Please complete Stage 1 first.', color='warning')
            return
        
        self.content_area.clear()
        with self.content_area:
            ui.spinner(size='lg').classes('absolute-center')
        
        self.runs = await check_for_descr_run(descr_config_id)
        self.selected_run_id = next(iter(self.runs), None) # Select the first run by default
        self.update_display()
        self.generate_button.enable()

    async def generate_and_display(self):
        """Generates a new run, which is a long-running task."""
        descr_config_id = app.storage.client.get('description_generation_config_id')
        
        # Disable buttons to prevent multiple clicks
        self.generate_button.disable()
        self.confirm_button.disable()

        with ui.dialog() as dialog, ui.card():
            ui.label('Generating new description...').classes('text-lg')
            ui.spinner(size='lg')
            ui.label('This can take a while. Feel free to browse other stages.').classes('text-sm text-gray-500')
            # Fun fact idea could be implemented here with a timer
        
        dialog.open()
        new_run = await generate_descriptions(descr_config_id) # API call
        dialog.close()
        
        self.runs.update(new_run)
        self.selected_run_id = next(iter(new_run), None) # Select the newly generated run
        self.update_display()
        self.generate_button.enable() # Re-enable after completion

    def update_display(self):
        """Re-renders the main content area based on the current state of self.runs."""
        self.content_area.clear()
        with self.content_area:
            if not self.runs:
                ui.label('No description runs available. Please fetch or generate one.').classes('text-gray-500 italic')
                self.confirm_button.disable()
                return

            # --- Run Selector ---
            with ui.row().classes('w-full items-center gap-4'):
                ui.label('Select a run to view and edit:').classes('font-semibold')
                ui.select(
                    options={run_id: f'Run ID: {run_id}' for run_id in self.runs.keys()},
                    value=self.selected_run_id,
                    on_change=lambda e: self.select_run(e.value)
                ).classes('w-48')

            # --- Editor Area ---
            if self.selected_run_id is not None:
                description = json.dumps(self.runs.get(self.selected_run_id, ''), indent=4)
                self.editor = ui.textarea(value=description).props('outlined') \
                    .classes('w-full min-h-[150px] mt-2')
                
                with ui.row().classes('justify-end w-full'):
                    ui.button('Save Changes', on_click=self.save_changes, icon='save')
            
            # Enable the confirm button if a run is selected
            self.confirm_button.enable() if self.selected_run_id is not None else self.confirm_button.disable()

    def select_run(self, run_id: int):
        """Updates the selected run ID and redraws the display."""
        self.selected_run_id = run_id
        self.update_display()

    def save_changes(self):
        """Saves the edited text from the textarea back into the state."""
        if self.selected_run_id is not None and self.editor:
            self.runs[self.selected_run_id] = self.editor.value
            ui.notify(f'Run {self.selected_run_id} saved!', color='positive')

    def confirm_selection(self):
        """Locks in the user's choice and proceeds to the next stage."""
        if self.selected_run_id is None:
            ui.notify('Please select a run to continue.', color='warning')
            return
        
        final_run_data = {
            'run_id': self.selected_run_id,
            'description': self.runs[self.selected_run_id]
        }
        
        # Store the final choice in client storage for the next stage
        app.storage.client['description'] = final_run_data['description']
        app.storage.client['run_id'] = final_run_data['run_id']
        ui.notify(f'Run {self.selected_run_id} confirmed.', color='positive')
        self.on_complete()

