"""Gen command implementation for VoxGuard CLI."""

from __future__ import annotations

import argparse
import sys

EXIT_OK = 0
EXIT_INTERNAL = 1
EXIT_INVALID_INPUT = 2
EXIT_POLICY_LINT = 3
EXIT_INVARIANT = 4


def _run_list_scenarios() -> int:
    from voxguard.gen import list_scenarios

    print("Available scenarios:")
    for s in list_scenarios():
        print(f"  {s}")
    return EXIT_OK


def _run_list_personas() -> int:
    from voxguard.gen import list_personas

    print("Available personas:")
    for p in list_personas():
        print(f"  {p}")
    return EXIT_OK


def _run_list_injectors() -> int:
    from voxguard.gen import list_available_injectors

    print("Available violation injectors:")
    for i in list_available_injectors():
        print(f"  {i}")
    return EXIT_OK


def _run_save_sample() -> int:
    from voxguard.gen.corpus import GenerationConfig, save_committed_sample

    config = GenerationConfig(
        master_seed=1337,
        num_calls=500,
        violation_rate=0.15,
        obfuscation_rate=0.1,
        split="sample",
        output_dir="src/voxguard/sample",
        family_split={f: "train" for f in ["f0", "f1", "f2", "f3", "f4", "f5"]},
    )
    print("Generating committed sample set (500 calls, seed 1337)...")
    save_committed_sample(config)
    print("Sample saved to src/voxguard/sample/")
    return EXIT_OK


def _run_verify_reproducibility(args: argparse.Namespace) -> int:
    from voxguard.gen.corpus import GenerationConfig, verify_reproducibility

    config = GenerationConfig(
        master_seed=args.seed,
        num_calls=args.n,
        violation_rate=args.violation_rate,
        obfuscation_rate=args.obfuscation_rate,
        split=args.split,
        output_dir=args.out,
        family_split={f: "train" for f in ["f0", "f1", "f2", "f3", "f4", "f5"]},
    )
    print(f"Verifying reproducibility with seed {args.seed}...")
    if verify_reproducibility(config):
        print("PASS: Regeneration produces identical output.")
    else:
        print("FAIL: Regeneration differs from original.")
        return EXIT_INTERNAL
    return EXIT_OK


def _validate_args(args: argparse.Namespace) -> int:
    if not 0 <= args.violation_rate <= 1:
        print("Error: violation-rate must be between 0 and 1", file=sys.stderr)
        return EXIT_INVALID_INPUT
    if not 0 <= args.obfuscation_rate <= 1:
        print("Error: obfuscation-rate must be between 0 and 1", file=sys.stderr)
        return EXIT_INVALID_INPUT
    return EXIT_OK


def _run_generate(args: argparse.Namespace) -> int:
    from voxguard.gen.corpus import GenerationConfig, generate_corpus

    config = GenerationConfig(
        master_seed=args.seed,
        num_calls=args.n,
        violation_rate=args.violation_rate,
        obfuscation_rate=args.obfuscation_rate,
        split=args.split,
        output_dir=args.out,
        family_split={f: "train" for f in ["f0", "f1", "f2", "f3", "f4", "f5"]},
    )

    print(f"Generating {args.n} synthetic calls with seed {args.seed}...")
    print(f"Violation rate: {args.violation_rate}, Obfuscation rate: {args.obfuscation_rate}")
    print(f"Split: {args.split}, Output: {args.out}")

    generate_corpus(config)

    print(f"Generation complete. Output written to {args.out}/")
    return EXIT_OK


def _run_gen(args: argparse.Namespace) -> int:
    """Run the generation subcommand."""
    if args.list_scenarios:
        return _run_list_scenarios()
    if args.list_personas:
        return _run_list_personas()
    if args.list_injectors:
        return _run_list_injectors()
    if args.save_sample:
        return _run_save_sample()
    if args.verify_reproducibility:
        return _run_verify_reproducibility(args)
    if (err := _validate_args(args)) != EXIT_OK:
        return err
    return _run_generate(args)


def _add_basic_gen_args(gen_p: argparse.ArgumentParser) -> None:
    """Add basic generation arguments."""
    gen_p.add_argument(
        "--n",
        type=int,
        default=100,
        help="Number of calls to generate (default: 100).",
    )
    gen_p.add_argument(
        "--seed",
        type=int,
        default=1337,
        help="Master random seed for reproducibility (default: 1337).",
    )
    gen_p.add_argument(
        "--violation-rate",
        type=float,
        default=0.15,
        help="Fraction of calls to inject with violations (default: 0.15).",
    )
    gen_p.add_argument(
        "--obfuscation-rate",
        type=float,
        default=0.1,
        help="Fraction of calls to apply obfuscation to (default: 0.1).",
    )
    gen_p.add_argument(
        "--split",
        choices=["train", "dev", "test", "sample"],
        default="train",
        help="Dataset split to generate (default: train).",
    )
    gen_p.add_argument(
        "--out",
        default="out/gen",
        help="Output directory for generated files (default: out/gen).",
    )


def _add_advanced_gen_args(gen_p: argparse.ArgumentParser) -> None:
    """Add advanced generation arguments."""
    gen_p.add_argument(
        "--list-scenarios",
        action="store_true",
        help="List available scenarios and exit.",
    )
    gen_p.add_argument(
        "--list-personas",
        action="store_true",
        help="List available personas and exit.",
    )
    gen_p.add_argument(
        "--list-injectors",
        action="store_true",
        help="List available violation injectors and exit.",
    )
    gen_p.add_argument(
        "--save-sample",
        action="store_true",
        help="Save the committed sample set (500 calls, seed 1337).",
    )
    gen_p.add_argument(
        "--verify-reproducibility",
        action="store_true",
        help="Verify that regeneration with same seed produces identical output.",
    )
    gen_p.add_argument(
        "--pack",
        default="src/voxguard/policy/packs/lending_voice_v1.yaml",
        help="Path to the YAML policy pack.",
    )


def add_gen_parser(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Add the gen subcommand parser."""
    gen_p = subparsers.add_parser("gen", help="Generate synthetic calls with ground-truth labels.")
    _add_basic_gen_args(gen_p)
    _add_advanced_gen_args(gen_p)


def run_gen(args: argparse.Namespace) -> int:
    """Entry point for the gen subcommand."""
    return _run_gen(args)
