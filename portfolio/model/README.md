# MiniLM inference files

The tokenizer and quantized ONNX weights are unmodified files from [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41), distributed under [Apache 2.0](LICENSE.txt). The upstream source paths, sizes and SHA-256 checksums are specified in copilot/model_setup.py. These files let the deployed application run its own CPU inference without contacting a remote generative AI service or downloading model weights at request time.
