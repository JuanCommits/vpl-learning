# vpl-learning

An open-source implementation of the **VPL\*** framework for active learning of context-free
grammars from neural networks treated as black boxes, via a reduction to regular tree languages.

Built from scratch following the framework of Barbot et al., and extended into a fully black-box
learner: it queries a target only through its binary accept/reject decisions, so it applies to any
string acceptor — RNNs, transformer classifiers, and large language models included.

## Status

🚧 **Code release in progress.** The full source is being cleaned up for publication and will be
pushed here shortly. Until then this repository is a placeholder for reference.

## What's here (once released)

- The TL\* / VPL\* learner and the BParse gate automaton
- The four membership policies as flags: **gated**, **raw**, **hybrid**, and the **leakage detector**
- The PAC equivalence oracle over trees, with a uniform tree sampler
- The acceptor wrapper that turns a probabilistic language model into a binary target
- The experiment suite (ICGI targets, JSON, Dyck-trained transformers, LLM wrappers)

## License

Released under the [MIT License](LICENSE).
