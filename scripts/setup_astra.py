from astrapy import DataAPIClient

from core.config import Settings
from database.astra_client import collection_definition


def main():
    s = Settings(database_provider="astra")
    db = DataAPIClient().get_database(
        s.astra_db_api_endpoint,
        token=s.astra_db_application_token.get_secret_value(),
        keyspace=s.astra_db_keyspace,
    )
    db.create_collection(
        s.astra_db_collection, definition=collection_definition(s.embedding_dimension)
    )
    print("Collection provisioned or compatible existing collection verified")


if __name__ == "__main__":
    main()
