class GeneratorFactory:
    """
    The Factory. Its job is to create a specific generator object
    based on an input, without the main script needing to
    know the details.
    """
    def __init__(self):
        # The 'registry' maps the user's input string
        # to the concrete class that needs to be created.
        self._generators = {
            "simple": SimplePromptGenerator,
            "cot": ChainOfThoughtGenerator,
            # Add new generators here
            # "few_shot": FewShotGenerator, 
        }

    def create_generator(self, 
                         generator_type: str, 
                         config: GenerationConfig) -> DescriptionGenerator:
        """
        The main factory method.
        
        :param generator_type: The string from user input (e.g., "simple").
        :param config: The configuration object for that specific generator.
        :return: An initialized instance of a DescriptionGenerator.
        """
        # Look up the class in the registry
        generator_class = self._generators.get(generator_type)
        
        if not generator_class:
            raise ValueError(f"Unknown generator type: '{generator_type}'. "
                             f"Available types are: {list(self._generators.keys())}")
        
        # Create and return an instance of that class,
        # passing it its required configuration.
        return generator_class(config=config)