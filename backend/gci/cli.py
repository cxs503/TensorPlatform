"""
CLI for GCI calculation.
Usage: tensor-gci --grids 1.0,0.5,0.25 --quantities 0.1,0.09,0.085
"""
import argparse
import json
import sys
from backend.gci.core import compute_gci

def main():
    parser = argparse.ArgumentParser(description="Compute Grid Convergence Index (GCI)")
    parser.add_argument("--grids", type=str, required=True, help="Comma-separated grid sizes (e.g., 1.0,0.5,0.25)")
    parser.add_argument("--quantities", type=str, required=True, help="Comma-separated quantities (e.g., 0.1,0.09,0.085)")
    parser.add_argument("--fs", type=float, default=1.25, help="Safety factor (default: 1.25)")
    parser.add_argument("--output", type=str, default=None, help="Output JSON file path")
    
    args = parser.parse_args()
    
    grids = [float(x) for x in args.grids.split(",")]
    quantities = [float(x) for x in args.quantities.split(",")]
    
    try:
        result = compute_gci(grids, quantities, fs=args.fs, verbose=True)
        if args.output:
            with open(args.output, "w") as f:
                json.dump(result, f, indent=2)
            print(f"Results saved to {args.output}")
        else:
            print(json.dumps(result, indent=2))
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
