# Gym Log

*what I planned and what I lifted are different records*

---

Say I plan three sets of ten, finish eight reps on the last set, then change next week's target to eight. When I look back, I want to see the ten, ten, eight I actually lifted. Editing the plan should never rewrite a workout.

## Two kinds of change

I keep exercises, equipment and plans in YAML files under version control. A change to my routine gets a readable diff. Automated checks catch mistakes like a repeated key before the plan reaches my iPad.

During a workout I need a much shorter path. I enter the weight and reps, and the app writes the set to PostgreSQL. I can pull up the session later or export the sets to CSV.

## The inconvenience I chose

A permanent change to my routine takes a commit and a deployment. That's a lot to ask of someone standing between sets. It works for me because I plan at a keyboard and train with an iPad. If I were designing for a coach who adjusts several clients' plans throughout the day, I'd give them an editor and store plan revisions in the database.

I designed the data model and reviewed the implementation. AI coding agents wrote the app under my direction.

[Read the plan format on GitHub](https://github.com/jasnbro/undercurrent/tree/main/gym_log) · [Open Gym Log (sign-in required)](https://gym.undercurrentlabs.dev/) · [See how ATLAS runs it](/work/atlas)
