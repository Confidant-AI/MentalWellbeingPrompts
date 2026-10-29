#!/usr/bin/python3
"""Reproduce SURF's estimate using its installed code, without submitting jobs."""

from pathlib import Path
import runpy


def main():
    source = Path('/usr/hpc/bin/budget-overview')
    # A non-main name loads functions without running the tool's CLI or logger.
    surf = runpy.run_path(str(source), run_name='surf_budget_read_only_reproduction')
    partitions = surf['process_partitions']()  # scontrol read only
    calculate = surf['calculate_cost']
    print(f'Calculation source: {source}')
    print('The installed squeue path treats OverSubscribe=NO as shared=False.')
    print('Slurm reports Exclusive=NO and AdminComment shared=1 for this job.')
    print()
    print(f'{"partition":12} {"tasks":>5} {"hours/task":>10} '
          f'{"partial node SBU":>18} {"tool SBU":>14} {"ratio":>7}')
    cases = [
        ('gpu_h100', 16, 6, 36),
        ('gpu_h100', 16, 6, 24),
        ('gpu_h100', 16, 4, 36),
        ('gpu_h100', 16, 3, 48),
        ('gpu_a100', 18, 6, 48),
        ('gpu_a100', 18, 6, 36),
    ]
    for partition, cpus, tasks, hours in cases:
        args = dict(
            partitions=partitions, start='', end='',
            timelimit=f'{hours}:00:00', partition=partition,
            ncpus=str(cpus), nnodes='1', reservation='',
            state='PENDING', weight=None,
        )
        partial, _ = calculate(**args, shared=True)
        inflated, _ = calculate(**args, shared=False)
        partial_sbu = tasks * partial / 3600
        inflated_sbu = tasks * inflated / 3600
        print(f'{partition:12} {tasks:5d} {hours:10d} '
              f'{partial_sbu:18,.2f} {inflated_sbu:14,.2f} '
              f'{inflated / partial:7.2f}')


if __name__ == '__main__':
    main()
