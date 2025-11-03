from enum import Enum
from typing import Any

from api.description_generation.monolithic_generator import MonolithicGenerator

from api.description_generation.base_description_generator import BaseDescriptionGenerator

class GeneratorType(Enum):
    """
    Enumeration of generator types, mapping to
    both an integer ID and a string key.
    """
    
    # Enum Member = (integer_id, string_value)
    MONOLITHIC       = (1, "simple")
    
    def __init__(self, id, string_key):
        """
        These attributes are now part of the enum member.
        """
        self.id = id
        self.string_key = string_key

    @classmethod
    def from_string_key(cls, key):
        """Helper to find the enum member from a string key."""
        for member in cls:
            if member.string_key == key:
                return member
        raise ValueError(f"'{key}' is not a valid string_key for {cls.__name__}")

    @classmethod
    def from_id(cls, id):
        """Helper to find the enum member from an integer ID."""
        for member in cls:
            if member.id == id:
                return member
        raise ValueError(f"'{id}' is not a valid id for {cls.__name__}")

class DescriptionGeneratorFactory:
    """
    The Factory. Its job is to create a specific generator object
    based on an input, without the main script needing to
    know the details.
    """
    def __init__(self):
        self._generators = {
            GeneratorType.MONOLITHIC: MonolithicGenerator
        }
            # Add new generators here 
          

    def create_generator(self, 
                         generator_method_id: int, 
                         config: Any) -> BaseDescriptionGenerator:
        """
        The main factory method.
        
        :param generator_type: The Enum member (e.g., GeneratorType.MONOLITHIC)
        :param config: The configuration object for that specific generator.
        :return: An initialized instance of a DescriptionGenerator.

        """

         # Convert the database ID into the correct Enum
        generator_type = GeneratorType.from_id(generator_method_id)
        # Look up the class in the registry
        generator_class = self._generators.get(generator_type)
        
        if not generator_class:
            raise ValueError(f"Unknown generator type: '{generator_type}'. "
                             f"Available types are: {list(self._generators.keys())}")
        
        # Create and return an instance of that class,
        # passing it its required configuration.
        return generator_class(config=config)
    

description_generator_factory = DescriptionGeneratorFactory()   