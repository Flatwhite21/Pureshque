def r1(x):
    return round(x, 1)


def fill_totals(recipe, weight, kcal, proteins, fats, carbs, servings):
    """Записывает в рецепт итоговое КБЖУ, КБЖУ на 100 г и на порцию."""
    k100 = 100 / weight
    recipe.servings = servings
    recipe.total_weight_g, recipe.total_calories = round(weight), round(kcal)
    recipe.total_proteins, recipe.total_fats, recipe.total_carbs = r1(proteins), r1(fats), r1(carbs)
    recipe.calories_per_100g, recipe.proteins_per_100g = round(kcal * k100), r1(proteins * k100)
    recipe.fats_per_100g, recipe.carbs_per_100g = r1(fats * k100), r1(carbs * k100)
    recipe.calories_per_serving, recipe.proteins_per_serving = round(kcal / servings), r1(proteins / servings)
    recipe.fats_per_serving, recipe.carbs_per_serving = r1(fats / servings), r1(carbs / servings)
