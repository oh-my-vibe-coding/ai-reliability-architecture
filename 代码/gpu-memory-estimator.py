#!/usr/bin/env python3
"""Estimate weight and KV payloads and compare an idealized per-GPU budget."""

import argparse
from decimal import Decimal, InvalidOperation
from fractions import Fraction

GB = 10**9
GIB = 2**30


def decimal_number(value):
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError('expected a finite number') from exc
    if not number.is_finite() or number < 0:
        raise argparse.ArgumentTypeError('expected a finite non-negative number')
    return Fraction(number)


def positive_integer(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError('expected a positive integer')
    return number


def weight_group(value):
    fields = value.split(':')
    if len(fields) not in (2, 4):
        raise argparse.ArgumentTypeError('use BILLION:BITS or BILLION:BITS:GROUP_SIZE:METADATA_BYTES')
    count = decimal_number(fields[0]) * GB
    bits = positive_integer(fields[1])
    if not count or count.denominator != 1:
        raise argparse.ArgumentTypeError('the parameter count must be a positive whole number')
    packed = (int(count) * bits + 7) // 8
    if len(fields) == 2:
        return packed
    group_size = positive_integer(fields[2])
    metadata = decimal_number(fields[3])
    groups = (int(count) + group_size - 1) // group_size
    return packed + groups * metadata


def size(value):
    if value.endswith('GiB'):
        return decimal_number(value[:-3]) * GIB
    if value.endswith('GB'):
        return decimal_number(value[:-2]) * GB
    raise argparse.ArgumentTypeError('include an explicit GB or GiB suffix')


def show_size(label, amount):
    print(f'{label:<32} {float(amount / GB):10.3f} GB  {float(amount / GIB):10.3f} GiB')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--weight', type=weight_group, action='append', required=True,
                        help='BILLION:BITS[:GROUP_SIZE:METADATA_BYTES], repeat for each format')
    parser.add_argument('--extra-weight', type=size, default=Fraction(0),
                        help='total additional weights, alignment or replication, e.g. 2GiB')
    parser.add_argument('--layers', type=positive_integer, required=True)
    parser.add_argument('--kv-elements', type=positive_integer, required=True,
                        help='stored elements per token per layer across K and V or MLA state')
    parser.add_argument('--kv-bytes', type=decimal_number, required=True,
                        help='effective bytes per element including scales if known')
    parser.add_argument('--context', type=positive_integer, required=True,
                        help='resident tokens per request including planned output')
    parser.add_argument('--concurrency', type=positive_integer, required=True)
    parser.add_argument('--page', type=positive_integer, default=1, help='tokens per KV page')
    parser.add_argument('--gpus', type=positive_integer, required=True)
    parser.add_argument('--kv-shards', type=positive_integer, default=1,
                        help='partition factor for one logical KV copy; 1 means full per-GPU copy')
    parser.add_argument('--gpu-memory', type=size, required=True, help='per GPU, e.g. 80GB or 80GiB')
    parser.add_argument('--overhead', type=size, default=Fraction(0), help='additional per GPU')
    parser.add_argument('--reserve', type=decimal_number, default=Fraction(0),
                        help='reserve fraction per GPU, e.g. 0.10')
    args = parser.parse_args()
    if args.gpus % args.kv_shards:
        parser.error('--kv-shards must divide --gpus in this equal partition model')
    if not args.kv_bytes or not args.gpu_memory or args.reserve >= 1:
        parser.error('KV bytes and GPU memory must be positive, and reserve must be in [0, 1)')

    rounded_context = (args.context + args.page - 1) // args.page * args.page
    bytes_per_token = args.layers * args.kv_elements * args.kv_bytes
    weights = sum(args.weight, args.extra_weight)
    logical_kv = rounded_context * args.concurrency * bytes_per_token
    per_gpu_weights = weights / args.gpus
    per_gpu_kv = logical_kv / args.kv_shards
    budget = args.gpu_memory * (1 - args.reserve) - args.overhead
    margin = budget - per_gpu_weights - per_gpu_kv

    print('Engineering estimate under equal weight partition and disjoint request KV pages.')
    print(f'KV: {float(bytes_per_token):g} B/token; {rounded_context * args.concurrency:,} allocated token slots')
    show_size('Total weights', weights)
    show_size('Logical KV before replication', logical_kv)
    show_size('Weights per GPU', per_gpu_weights)
    show_size('KV per GPU', per_gpu_kv)
    show_size('Budget for weights + KV per GPU', budget)
    show_size('Remaining budget per GPU', margin)
    if margin < 0:
        print('OUTCOME: over budget under these assumptions.')
    else:
        print('OUTCOME: within the idealized budget. Verify actual rank allocation and startup peak.')


if __name__ == '__main__':
    main()
