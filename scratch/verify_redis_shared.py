from reliability_lab.cache import SharedRedisCache
import time

def verify_shared_state():
    url = "redis://localhost:6379/0"
    c1 = SharedRedisCache(url, 60, 0.5, prefix="rl:verify:")
    c2 = SharedRedisCache(url, 60, 0.5, prefix="rl:verify:")
    
    c1.flush()
    query = "is state shared?"
    response = "yes it is"
    
    print(f"Setting in c1: '{query}' -> '{response}'")
    c1.set(query, response)
    
    cached, score = c2.get(query)
    print(f"Getting from c2: '{cached}' with score {score}")
    
    if cached == response:
        print("VERIFIED: State is shared across instances.")
    else:
        print("FAILED: State is not shared.")
    
    c1.close()
    c2.close()

if __name__ == "__main__":
    verify_shared_state()
