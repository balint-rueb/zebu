import httpx
from nicegui import ui, app

class DescriptionGenerationMethodSelector:
    """
    A UI component that fetches, displays, and allows selection of DescrMethodSelector
    description generation methods. The selected method's ID is 
    saved to app.storage.client.
    """
    def __init__(self, methods: list):
        """
        A simple, synchronous constructor that builds the UI from the
        fetched data.
        :param methods: A list of method dictionaries, e.g.,
                        [{"id": 1, "name": "Method A", "description": "..."}]
        """
        self.methods = methods
        self.build_ui()

    @classmethod
    async def create(cls):
        """
        The async factory. It fetches data, initializes storage, and returns
        a fully populated instance of the class.
        """
        fetched_methods = [] # Default to an empty list
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get('http://back-end:8000/api/descr-gen-methods')
                response.raise_for_status()
                fetched_methods = response.json()
        except httpx.RequestError as e:
            ui.notify(f"Could not load generation methods: {e}", color='negative')

        # Initialize the storage key with a default value (None)
        app.storage.client.setdefault('description_generation_method_id', None)
        
        # Create an instance, passing the fetched data to the constructor
        return cls(methods=fetched_methods)

    def build_ui(self):
        """Builds the UI elements based on the provided methods."""
        with ui.column().classes('w-full'):
            if not self.methods:
                ui.label('No description generation methods found.').classes('mx-auto text-gray-500')
                return

            ui.label('Select a generation method:').classes('mb-2 font-semibold')
            
            # 1. Create a radio group for selection.
            # The options are a dictionary of {value: label}.
            radio_options = {method['id']: method['name'] for method in self.methods}
            ui.radio(radio_options, value=None) \
              .bind_value(app.storage.client, 'description_generation_method_id')

            ui.label('Review method details:').classes('mt-4 mb-2 font-semibold')
            
            # 2. Create an expansion list for viewing the descriptions.
            with ui.list().props('bordered separator').classes('w-full rounded-lg'):
                for method in self.methods:
                    # Use the method name as the expansion label
                    with ui.expansion(method['name'], icon='info').classes('w-full'):
                        with ui.card():
                            with ui.card_section():
                                # Display the description inside
                                ui.markdown(f"**Description:**\n\n---\n\n{method['description']}")