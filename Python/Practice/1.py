"""
nums = [2, 7, 11, 15]
target = 9
the expected output is:
[0, 1]

"""
nums = [2, 7, 11, 15]
target = 9

def target_finder(nums, target):
    seen = {}

    for i, x in enumerate(nums):
        complement = target - x

        if complement in seen:
            return [seen[complement], i]

        seen[x] = i

    return []

print(target_finder(nums, target))

"""
Your approach says:

"For every number, search the entire list to find its complement."

The seen approach says:

"I'll remember the numbers I've already encountered, so I don't have to search the list again
"""
def my_version(nums, target):
    for i, x in enumerate(nums):
        complement = target - x

        if complement in nums:
            complement_index = nums.index(complement)

            if complement_index != i:
                return [complement_index, i]


