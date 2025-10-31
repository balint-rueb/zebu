from nicegui import ui,app

class DescriptionGenerationConfigUI:
    """A class to create and manage the advanced configuration UI panel."""
    def __init__(self):
        """Initializes the DescriptionGenerationConfigUI component and builds the UI."""
        self.create_ui()

    def create_ui(self):
        """Creates the expansion panel with all controls bound to app.storage.client."""
        with ui.expansion('Advanced Configuration for Description Generation', icon='settings').classes('w-full mt-6 border rounded-lg'):
            with ui.card().classes('w-full'):

                # --- Basic Sampling Parameters ---
                with ui.card_section():
                    ui.label('Basic Sampling').classes('text-lg font-semibold')
                    with ui.row().classes('w-full items-center'):
                        temp = ui.number(label='Temperature', value=0.8, min=0, max=2, step=0.1, format='%.1f').props('dense').classes('w-1/2').bind_value(app.storage.client, 'temperature')
                        with temp:
                            ui.tooltip('Controls creativity. Higher values are more creative, lower values are more deterministic.')

                        top_k = ui.number(label='Top K', value=40, min=0, step=1).props('dense').classes('w-1/2').bind_value(app.storage.client, 'top_k')
                        with top_k:
                            ui.tooltip('Reduces nonsense generation. Lower is more conservative. (0 = disabled)')

                        top_p = ui.number(label='Top P', value=0.9, min=0, max=1, step=0.05, format='%.2f').props('dense').classes('w-1/2').bind_value(app.storage.client, 'top_p')
                        with top_p:
                            ui.tooltip('Lower is more focused, higher is more diverse. (1.0 = disabled)')

                        min_p = ui.number(label='Min P', value=0.0, min=0, max=1, step=0.01, format='%.2f').props('dense').classes('w-1/2').bind_value(app.storage.client, 'min_p')
                        with min_p:
                            ui.tooltip('Sets a minimum probability for tokens. (0.0 = disabled)')

                        tfs_z = ui.number(label='Tail Free Sampling (TFS Z)', value=1.0, min=0, step=0.1, format='%.1f').props('dense').classes('w-1/2').bind_value(app.storage.client, 'tfs_z')
                        with tfs_z:
                            ui.tooltip('Reduces impact of less probable tokens. (1.0 = disabled)')

                # --- Mirostat Sampling ---
                with ui.card_section():
                    ui.label('Mirostat Sampling').classes('text-lg font-semibold')
                    with ui.row().classes('w-full items-center'):
                        mirostat = ui.select({0: 'Disabled', 1: 'Mirostat v1', 2: 'Mirostat v2'}, value=0, label='Mirostat').props('dense').classes('w-1/3').bind_value(app.storage.client, 'mirostat')
                        with mirostat:
                            ui.tooltip('An alternative sampling method that controls perplexity.')

                        mirostat_tau = ui.number(label='Mirostat Tau', value=5.0, step=0.1, format='%.1f').props('dense').classes('w-1/3').bind_value(app.storage.client, 'mirostat_tau')
                        with mirostat_tau:
                            ui.tooltip('Controls the balance between coherence and diversity.')

                        mirostat_eta = ui.number(label='Mirostat Eta', value=0.1, step=0.01, format='%.2f').props('dense').classes('w-1/3').bind_value(app.storage.client, 'mirostat_eta')
                        with mirostat_eta:
                            ui.tooltip('Controls the learning rate of the algorithm.')

                # --- Repetition Control ---
                with ui.card_section():
                    ui.label('Repetition Control').classes('text-lg font-semibold')
                    with ui.row().classes('w-full items-center'):
                        repeat_penalty = ui.number(label='Repeat Penalty', value=1.1, min=1.0, step=0.1, format='%.1f').props('dense').classes('w-1/2').bind_value(app.storage.client, 'repeat_penalty')
                        with repeat_penalty:
                            ui.tooltip('Penalizes repetitions. Higher values penalize more. (1.0 = disabled)')

                        repeat_last_n = ui.number(label='Repeat Last N', value=64, min=-1, step=1).props('dense').classes('w-1/2').bind_value(app.storage.client, 'repeat_last_n')
                        with repeat_last_n:
                            ui.tooltip('How far back to look for repetitions. (-1 = context size, 0 = disabled)')

                # --- Generation & Context ---
                with ui.card_section():
                    ui.label('Generation & Context').classes('text-lg font-semibold')
                    with ui.row().classes('w-full items-center'):
                        num_predict = ui.number(label='Max Tokens (num_predict)', value=128, min=-2, step=64).props('dense').classes('w-1/2').bind_value(app.storage.client, 'num_predict')
                        with num_predict:
                            ui.tooltip('Maximum tokens to generate. (-1 = infinite, -2 = fill context)')

                        num_ctx = ui.number(label='Context Size (num_ctx)', value=2048, min=0, step=256).props('dense').classes('w-1/2').bind_value(app.storage.client, 'num_ctx')
                        with num_ctx:
                            ui.tooltip('The size of the context window.')

                # --- Miscellaneous ---
                with ui.card_section():
                    ui.label('Miscellaneous').classes('text-lg font-semibold')
                    with ui.row().classes('w-full items-center'):
                        seed = ui.number(label='Seed',value = 42, min=0, step=1).props('dense').classes('w-1/2').bind_value(app.storage.client, 'seed')
                        with seed:
                            ui.tooltip('Set a seed for reproducible results.')

                        stop = ui.input(label='Stop Sequences', value='').props('dense outlined').classes('w-1/2')
                        app.storage.client['stop'] = [""]
                        stop.on_value_change(lambda e: app.storage.client.update({'stop': [s.strip() for s in e.value.split(',')] if e.value else [""]}))
                        with stop:
                            ui.tooltip('Comma-separated sequences to stop generation.')