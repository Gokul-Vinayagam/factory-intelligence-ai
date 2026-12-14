"""Forward localhost-published ports to two fixed services on the internal network."""

import asyncio
from functools import partial


async def forward(reader, writer):
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    finally:
        writer.close()


async def connection(reader, writer, *, target, port):
    upstream = None
    tasks = []
    try:
        source, upstream = await asyncio.wait_for(asyncio.open_connection(target, port), timeout=10)
        tasks = [
            asyncio.create_task(forward(reader, upstream)),
            asyncio.create_task(forward(source, writer)),
        ]
        await asyncio.gather(*tasks)
    except (OSError, TimeoutError):
        pass
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for stream in (writer, upstream):
            if stream is not None:
                stream.close()
                try:
                    await stream.wait_closed()
                except OSError:
                    pass


async def main():
    servers = []
    for target, port in (("backend", 8000), ("dashboard", 8501)):
        handler = partial(connection, target=target, port=port)
        servers.append(await asyncio.start_server(handler, "0.0.0.0", port))
    try:
        await asyncio.gather(*(server.serve_forever() for server in servers))
    finally:
        for server in servers:
            server.close()
        await asyncio.gather(*(server.wait_closed() for server in servers))


if __name__ == "__main__":
    asyncio.run(main())
